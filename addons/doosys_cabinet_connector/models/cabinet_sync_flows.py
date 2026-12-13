"""Flux de synchronisation (montants : client → cabinet ; descendants : cabinet → client).

Côté client, seuls les modèles standard d'Odoo (16 → 20) sont utilisés : le module n'a pas besoin d'y être installé.
Chaque flux lit depuis un horodatage (`write_date` distant, mémorisé par flux), compare une empreinte des données à
celle de la table de correspondance et ne crée / modifie que ce qui a changé. Les erreurs par enregistrement sont
consignées dans l'exécution sans arrêter le lot.
"""
import base64
import logging

from odoo import Command, _, fields, models
from odoo.tools import float_compare

_logger = logging.getLogger(__name__)

PARTNER_FIELDS = ['name', 'is_company', 'company_type', 'vat', 'email', 'phone', 'mobile', 'street', 'street2', 'city',
                  'zip', 'country_id', 'parent_id', 'ref', 'comment', 'ma_ice', 'ma_if', 'ma_rc', 'ma_cnss', 'ma_tp', 'write_date']
PARTNER_COPY = ['name', 'is_company', 'vat', 'email', 'phone', 'mobile', 'street', 'street2', 'city', 'zip', 'ref', 'comment',
                'ma_ice', 'ma_if', 'ma_rc', 'ma_cnss', 'ma_tp']
PRODUCT_FIELDS = ['name', 'default_code', 'barcode', 'type', 'detailed_type', 'list_price', 'standard_price', 'sale_ok',
                  'purchase_ok', 'taxes_id', 'supplier_taxes_id', 'write_date']
PRODUCT_TYPES = {'product': 'consu', 'consu': 'consu', 'service': 'service', 'combo': 'combo'}
MOVE_TYPES = ['out_invoice', 'out_refund', 'in_invoice', 'in_refund', 'entry']
MOVE_FIELDS = ['name', 'move_type', 'date', 'invoice_date', 'invoice_date_due', 'ref', 'partner_id', 'journal_id',
               'currency_id', 'narration', 'amount_total', 'amount_untaxed', 'write_date']
LINE_FIELDS = ['move_id', 'account_id', 'partner_id', 'name', 'debit', 'credit', 'quantity', 'price_unit', 'discount',
               'tax_ids', 'product_id', 'display_type', 'date_maturity']
PAYMENT_FIELDS = ['name', 'payment_type', 'partner_type', 'partner_id', 'amount', 'date', 'memo', 'ref', 'journal_id',
                  'state', 'currency_id', 'write_date']
STATEMENT_LINE_FIELDS = ['date', 'payment_ref', 'amount', 'partner_id', 'journal_id', 'ref', 'write_date']
ATTACHMENT_MIMETYPES = ['application/pdf', 'image/jpeg', 'image/png']


def m2o_id(value):
    if isinstance(value, (list, tuple)):
        return value[0] if value else False
    return value or False


def m2o_name(value):
    if isinstance(value, (list, tuple)) and len(value) > 1:
        return value[1]
    return False


def ids_of(value):
    return [m2o_id(v) if isinstance(v, (list, tuple)) else v for v in (value or [])]


class CabinetSyncEndpointFlows(models.Model):
    _inherit = 'cabinet.sync.endpoint'

    # ------------------------------------------------------------------------------------------------------------------
    # Aides côté distant
    # ------------------------------------------------------------------------------------------------------------------
    def _rkw(self, client, **extra):
        """kwargs RPC : contexte sur la société distante (la plupart des modèles comptables en dépendent)."""
        ctx = {'allowed_company_ids': [self.remote_company_id], 'active_test': False}
        ctx.update(extra)
        return {'context': ctx}

    def _rdomain_company(self, client, model):
        rc = self.remote_company_id
        available = client.fields(model)
        if model == 'account.account' and 'company_ids' in available:   # Odoo 18+
            return [('company_ids', 'in', [rc])]
        if 'company_id' in available:
            return [('company_id', 'in', [rc, False])]
        return []

    def _rfields(self, client, model, wanted):
        available = client.fields(model)
        return [f for f in wanted if f in available]

    def _rsearch(self, client, model, domain, wanted, **kw):
        return client.search_read(model, self._rdomain_company(client, model) + domain,
                                  self._rfields(client, model, wanted), **self._rkw(client), **kw)

    def _rread_cache(self, client, model, ids, wanted, cache):
        missing = [i for i in set(ids) if i and i not in cache]
        if missing:
            for rec in client.search_read(model, [('id', 'in', missing)], self._rfields(client, model, wanted),
                                          **self._rkw(client)):
                cache[rec['id']] = rec
        return cache

    def _since_domain(self, flow, date_field='date'):
        domain = []
        wm = self._watermark(flow)
        if wm:
            domain.append(('write_date', '>', wm))
        if self.since_date and date_field:
            domain.append((date_field, '>=', fields.Date.to_string(self.since_date)))
        return domain

    # ------------------------------------------------------------------------------------------------------------------
    # Aides côté cabinet
    # ------------------------------------------------------------------------------------------------------------------
    def _local_account(self, code, name=None, account_type=None, reconcile=False, create=True):
        company = self.company_id
        Account = self.env['account.account'].sudo().with_company(company)
        account = Account.search([*Account._check_company_domain(company), ('code', '=', code)], limit=1)
        if not account and create and code and account_type:
            account = Account.create({'code': code, 'name': name or code, 'account_type': account_type,
                                      'reconcile': reconcile, 'company_ids': [Command.set([company.id])]})
        return account

    def _local_journal(self, code, name=None, jtype=None):
        company = self.company_id
        Journal = self.env['account.journal'].sudo().with_company(company)
        journal = Journal.search([('company_id', '=', company.id), ('code', '=', code)], limit=1) if code else Journal
        if not journal and jtype:
            journal = Journal.search([('company_id', '=', company.id), ('type', '=', jtype)], limit=1)
        if not journal and code and jtype:
            journal = Journal.create({'name': name or code, 'code': code[:5], 'type': jtype, 'company_id': company.id})
        return journal

    def _local_tax(self, rtax):
        """Taxe locale équivalente à une taxe distante (même usage, même type et même taux ; sinon même nom)."""
        if not rtax:
            return self.env['account.tax']
        Tax = self.env['account.tax'].sudo().with_company(self.company_id)
        domain = [('company_id', '=', self.company_id.id), ('type_tax_use', '=', rtax.get('type_tax_use'))]
        tax = Tax.search(domain + [('amount_type', '=', rtax.get('amount_type')), ('amount', '=', rtax.get('amount'))],
                         order='sequence, id', limit=1)
        return tax or Tax.search(domain + [('name', '=', rtax.get('name'))], limit=1)

    def _local_currency(self, value):
        name = m2o_name(value)
        return self.env['res.currency'].with_context(active_test=False).search([('name', '=', name)], limit=1) if name else False

    def _local_partner(self, client, rid, job, cache):
        if not rid:
            return self.env['res.partner']
        partner = self._local('res.partner', rid)
        if partner:
            return partner
        self._rread_cache(client, 'res.partner', [rid], PARTNER_FIELDS, cache)
        return self._import_partner(client, cache[rid], job, cache) if rid in cache else self.env['res.partner']

    def _local_product(self, client, rid, job, caches):
        if not rid:
            return self.env['product.product']
        product = self._local('product.product', rid)
        if product:
            return product
        self._rread_cache(client, 'product.product', [rid], PRODUCT_FIELDS, caches['products'])
        if rid not in caches['products']:
            return self.env['product.product']
        return self._import_product(client, caches['products'][rid], job, caches)

    # ------------------------------------------------------------------------------------------------------------------
    # Flux montants
    # ------------------------------------------------------------------------------------------------------------------
    def _import_partner(self, client, rvals, job, cache):
        Partner = self.env['res.partner'].sudo()
        payload = {k: v for k, v in rvals.items() if k not in ('id', 'write_date')}
        h = self._hash(payload)
        entry = self._map_get('res.partner', remote_id=rvals['id'])
        local = Partner.browse(entry.local_id).exists() if entry else Partner
        if local and entry.hash == h:
            job.count_skipped += 1
            return local
        vals = {k: rvals[k] for k in PARTNER_COPY if k in rvals and k in Partner._fields}
        if 'company_type' in rvals and 'is_company' not in rvals:
            vals['is_company'] = rvals['company_type'] == 'company'
        country = m2o_name(rvals.get('country_id'))
        if country:
            vals['country_id'] = self.env['res.country'].search([('name', '=ilike', country)], limit=1).id or False
        parent_rid = m2o_id(rvals.get('parent_id'))
        if parent_rid:
            parent = self._local_partner(client, parent_rid, job, cache)
            vals['parent_id'] = parent.id or False
        if local:
            local.write(vals)
            job.count_updated += 1
        else:
            domain = [('company_id', 'in', [self.company_id.id, False])]
            if vals.get('vat'):
                local = Partner.search(domain + [('vat', '=', vals['vat'])], limit=1)
            if not local and vals.get('name'):
                local = Partner.search(domain + [('name', '=ilike', vals['name']), ('parent_id', '=', vals.get('parent_id') or False)],
                                       limit=1)
            if local:
                local.write(vals)
                job.count_updated += 1
            else:
                vals['company_id'] = self.company_id.id
                local = Partner.create(vals)
                job.count_created += 1
        self._map_set('res.partner', rvals['id'], local.id, h, remote_write_date=rvals.get('write_date'))
        return local

    def _flow_up_partners(self, job, client):
        cache = {}
        records = self._rsearch(client, 'res.partner', self._since_domain('up_partners', None), PARTNER_FIELDS, order='id')
        job.count_read = len(records)
        for r in records:
            cache[r['id']] = r
            try:
                with self.env.cr.savepoint():
                    self._import_partner(client, r, job, cache)
            except Exception as exc:  # noqa: BLE001
                job._record_error("tiers %s « %s »" % (r['id'], r.get('name')), exc)
            self._set_watermark('up_partners', r.get('write_date'))

    def _import_product(self, client, rvals, job, caches):
        Product = self.env['product.product'].sudo()
        payload = {k: v for k, v in rvals.items() if k not in ('id', 'write_date')}
        h = self._hash(payload)
        entry = self._map_get('product.product', remote_id=rvals['id'])
        local = Product.browse(entry.local_id).exists() if entry else Product
        if local and entry.hash == h:
            job.count_skipped += 1
            return local
        rtype = rvals.get('detailed_type') or rvals.get('type') or 'consu'
        vals = {'name': rvals.get('name'), 'default_code': rvals.get('default_code') or False,
                'barcode': rvals.get('barcode') or False, 'type': PRODUCT_TYPES.get(rtype, 'consu'),
                'list_price': rvals.get('list_price') or 0.0, 'sale_ok': rvals.get('sale_ok', True),
                'purchase_ok': rvals.get('purchase_ok', True)}
        for rfield, lfield in (('taxes_id', 'taxes_id'), ('supplier_taxes_id', 'supplier_taxes_id')):
            rids = ids_of(rvals.get(rfield))
            if rids:
                self._rread_cache(client, 'account.tax', rids, ['name', 'amount', 'amount_type', 'type_tax_use'], caches['taxes'])
                taxes = self.env['account.tax']
                for rid in rids:
                    taxes |= self._local_tax(caches['taxes'].get(rid))
                vals[lfield] = [Command.set(taxes.ids)]
        if local:
            local.write(vals)
            job.count_updated += 1
        else:
            domain = [('company_id', 'in', [self.company_id.id, False])]
            if vals.get('default_code'):
                local = Product.search(domain + [('default_code', '=', vals['default_code'])], limit=1)
            if not local:
                local = Product.search(domain + [('name', '=ilike', vals['name'])], limit=1)
            if local:
                local.write(vals)
                job.count_updated += 1
            else:
                vals['company_id'] = self.company_id.id
                local = Product.create(vals)
                job.count_created += 1
        if rvals.get('standard_price') is not None:
            local.with_company(self.company_id).standard_price = rvals['standard_price'] or 0.0
        self._map_set('product.product', rvals['id'], local.id, h, remote_write_date=rvals.get('write_date'))
        return local

    def _flow_up_products(self, job, client):
        caches = {'taxes': {}, 'products': {}}
        records = self._rsearch(client, 'product.product', self._since_domain('up_products', None), PRODUCT_FIELDS, order='id')
        job.count_read = len(records)
        for r in records:
            caches['products'][r['id']] = r
            try:
                with self.env.cr.savepoint():
                    self._import_product(client, r, job, caches)
            except Exception as exc:  # noqa: BLE001
                job._record_error("produit %s « %s »" % (r['id'], r.get('name')), exc)
            self._set_watermark('up_products', r.get('write_date'))

    def _flow_up_moves(self, job, client):
        domain = [('state', '=', 'posted'), ('move_type', 'in', MOVE_TYPES)] + self._since_domain('up_moves', 'date')
        # les écritures générées par les paiements et les relevés arrivent par leurs propres flux
        domain += [(f, '=', False) for f in ('payment_id', 'statement_line_id') if f in client.fields('account.move')]
        moves = self._rsearch(client, 'account.move', domain, MOVE_FIELDS, order='date, id')
        job.count_read = len(moves)
        if not moves:
            return
        lines_by_move = {}
        for line in client.search_read('account.move.line', [('move_id', 'in', [m['id'] for m in moves])],
                                       self._rfields(client, 'account.move.line', LINE_FIELDS), **self._rkw(client),
                                       order='move_id, id'):
            lines_by_move.setdefault(m2o_id(line['move_id']), []).append(line)
        caches = {'accounts': {}, 'journals': {}, 'taxes': {}, 'partners': {}, 'products': {}}
        all_lines = [l for ls in lines_by_move.values() for l in ls]
        self._rread_cache(client, 'account.account', [m2o_id(l.get('account_id')) for l in all_lines],
                          ['code', 'name', 'account_type', 'reconcile'], caches['accounts'])
        self._rread_cache(client, 'account.journal', [m2o_id(m.get('journal_id')) for m in moves],
                          ['code', 'name', 'type'], caches['journals'])
        self._rread_cache(client, 'account.tax', [t for l in all_lines for t in ids_of(l.get('tax_ids'))],
                          ['name', 'amount', 'amount_type', 'type_tax_use'], caches['taxes'])
        for rmove in moves:
            try:
                with self.env.cr.savepoint():
                    self._import_move(client, rmove, lines_by_move.get(rmove['id'], []), job, caches)
            except Exception as exc:  # noqa: BLE001
                job._record_error("pièce %s" % rmove.get('name'), exc)
            self._set_watermark('up_moves', rmove.get('write_date'))

    def _import_move(self, client, rmove, rlines, job, caches):
        Move = self.env['account.move'].sudo().with_company(self.company_id)
        payload = {'move': {k: v for k, v in rmove.items() if k not in ('id', 'write_date')},
                   'lines': [{k: v for k, v in l.items() if k != 'id'} for l in rlines]}
        h = self._hash(payload)
        entry = self._map_get('account.move', remote_id=rmove['id'])
        if entry:
            local = Move.browse(entry.local_id).exists()
            if local and entry.hash == h:
                job.count_skipped += 1
                return local
            if local:
                job._log(_("AVERTISSEMENT pièce %s modifiée chez le client après import (%s) : à vérifier manuellement.",
                           rmove.get('name'), local.name))
                job.count_skipped += 1
                self._map_set('account.move', rmove['id'], local.id, h, remote_write_date=rmove.get('write_date'))
                return local
        rjournal = caches['journals'].get(m2o_id(rmove.get('journal_id'))) or {}
        move_type = rmove.get('move_type') or 'entry'
        default_jtype = {'out_invoice': 'sale', 'out_refund': 'sale', 'in_invoice': 'purchase', 'in_refund': 'purchase'}.get(move_type, 'general')
        journal = self._local_journal(rjournal.get('code'), rjournal.get('name'), rjournal.get('type') or default_jtype)
        partner = self._local_partner(client, m2o_id(rmove.get('partner_id')), job, caches['partners'])
        currency = self._local_currency(rmove.get('currency_id'))
        vals = {'move_type': move_type, 'company_id': self.company_id.id, 'journal_id': journal.id,
                'partner_id': partner.id or False, 'date': rmove.get('date'), 'ref': rmove.get('ref') or False,
                'narration': rmove.get('narration') or False,
                'cabinet_sync_endpoint_id': self.id, 'cabinet_sync_remote_name': rmove.get('name')}
        if currency and currency != self.company_id.currency_id:
            vals['currency_id'] = currency.id
        if move_type != 'entry':
            vals.update(invoice_date=rmove.get('invoice_date') or rmove.get('date'),
                        invoice_date_due=rmove.get('invoice_date_due') or False, ref=rmove.get('ref') or rmove.get('name'))
            lines = []
            for l in rlines:
                if (l.get('display_type') or 'product') != 'product':
                    continue
                racc = caches['accounts'].get(m2o_id(l.get('account_id'))) or {}
                account = self._local_account(racc.get('code'), racc.get('name'), racc.get('account_type'), racc.get('reconcile'))
                taxes = self.env['account.tax']
                for tid in ids_of(l.get('tax_ids')):
                    tax = self._local_tax(caches['taxes'].get(tid))
                    if not tax:
                        job._log(_("AVERTISSEMENT pièce %s : taxe distante « %s » sans équivalent local, ligne importée sans taxe.",
                                   rmove.get('name'), (caches['taxes'].get(tid) or {}).get('name')))
                    taxes |= tax
                product = self._local_product(client, m2o_id(l.get('product_id')), job, caches)
                line_vals = {'name': l.get('name') or product.display_name or '/', 'quantity': l.get('quantity') or 1.0,
                             'price_unit': l.get('price_unit') or 0.0, 'discount': l.get('discount') or 0.0,
                             'tax_ids': [Command.set(taxes.ids)]}
                if product:
                    line_vals['product_id'] = product.id
                if account:
                    line_vals['account_id'] = account.id
                lines.append(Command.create(line_vals))
            vals['invoice_line_ids'] = lines
            move = Move.with_context(default_move_type=move_type).create(vals)
            if float_compare(move.amount_total, rmove.get('amount_total') or 0.0, precision_digits=2) != 0:
                job._log(_("AVERTISSEMENT pièce %s : total local %.2f ≠ total client %.2f (taxes ou arrondis).",
                           rmove.get('name'), move.amount_total, rmove.get('amount_total') or 0.0))
        else:
            lines = []
            for l in rlines:
                racc = caches['accounts'].get(m2o_id(l.get('account_id'))) or {}
                account = self._local_account(racc.get('code'), racc.get('name'), racc.get('account_type'), racc.get('reconcile'))
                if not account:
                    raise ValueError(_("compte %s introuvable et non créable", racc.get('code') or m2o_id(l.get('account_id'))))
                lpartner = self._local_partner(client, m2o_id(l.get('partner_id')), job, caches['partners'])
                lines.append(Command.create({'account_id': account.id, 'partner_id': lpartner.id or False,
                                             'name': l.get('name') or '/', 'debit': l.get('debit') or 0.0,
                                             'credit': l.get('credit') or 0.0, 'date_maturity': l.get('date_maturity') or False}))
            vals['line_ids'] = lines
            move = Move.create(vals)
        move.action_post()
        job.count_created += 1
        self._map_set('account.move', rmove['id'], move.id, h, remote_write_date=rmove.get('write_date'))
        return move

    def _flow_up_payments(self, job, client):
        domain = [('state', 'in', ['posted', 'in_process', 'paid'])] + self._since_domain('up_payments', 'date')
        records = self._rsearch(client, 'account.payment', domain, PAYMENT_FIELDS, order='date, id')
        job.count_read = len(records)
        caches = {'journals': {}, 'partners': {}}
        self._rread_cache(client, 'account.journal', [m2o_id(r.get('journal_id')) for r in records], ['code', 'name', 'type'],
                          caches['journals'])
        Payment = self.env['account.payment'].sudo().with_company(self.company_id)
        for r in records:
            try:
                with self.env.cr.savepoint():
                    payload = {k: v for k, v in r.items() if k not in ('id', 'write_date', 'state')}
                    h = self._hash(payload)
                    entry = self._map_get('account.payment', remote_id=r['id'])
                    if entry:
                        job.count_skipped += 1
                        if entry.hash != h:
                            job._log(_("AVERTISSEMENT paiement %s modifié chez le client après import : à vérifier.", r.get('name')))
                        continue
                    rjournal = caches['journals'].get(m2o_id(r.get('journal_id'))) or {}
                    journal = self._local_journal(rjournal.get('code'), rjournal.get('name'), rjournal.get('type') or 'bank')
                    partner = self._local_partner(client, m2o_id(r.get('partner_id')), job, caches['partners'])
                    payment = Payment.create({
                        'company_id': self.company_id.id, 'journal_id': journal.id, 'partner_id': partner.id or False,
                        'payment_type': r.get('payment_type') or 'inbound', 'partner_type': r.get('partner_type') or 'customer',
                        'amount': r.get('amount') or 0.0, 'date': r.get('date'), 'memo': r.get('memo') or r.get('ref') or r.get('name'),
                    })
                    payment.action_post()
                    if payment.move_id:
                        payment.move_id.write({'cabinet_sync_endpoint_id': self.id, 'cabinet_sync_remote_name': r.get('name')})
                    job.count_created += 1
                    self._map_set('account.payment', r['id'], payment.id, h, remote_write_date=r.get('write_date'))
            except Exception as exc:  # noqa: BLE001
                job._record_error("paiement %s" % r.get('name'), exc)
            self._set_watermark('up_payments', r.get('write_date'))
        if job.count_created:
            job._log(_("Les paiements importés ne sont pas lettrés automatiquement avec les factures : utiliser le lettrage."))

    def _flow_up_statements(self, job, client):
        domain = self._since_domain('up_statements', 'date')
        records = self._rsearch(client, 'account.bank.statement.line', domain, STATEMENT_LINE_FIELDS, order='date, id')
        job.count_read = len(records)
        caches = {'journals': {}, 'partners': {}}
        self._rread_cache(client, 'account.journal', [m2o_id(r.get('journal_id')) for r in records], ['code', 'name', 'type'],
                          caches['journals'])
        Line = self.env['account.bank.statement.line'].sudo().with_company(self.company_id)
        for r in records:
            try:
                with self.env.cr.savepoint():
                    payload = {k: v for k, v in r.items() if k not in ('id', 'write_date')}
                    h = self._hash(payload)
                    entry = self._map_get('account.bank.statement.line', remote_id=r['id'])
                    if entry:
                        job.count_skipped += 1
                        continue
                    rjournal = caches['journals'].get(m2o_id(r.get('journal_id'))) or {}
                    journal = self._local_journal(rjournal.get('code'), rjournal.get('name'), rjournal.get('type') or 'bank')
                    partner = self._local_partner(client, m2o_id(r.get('partner_id')), job, caches['partners'])
                    line = Line.create({'company_id': self.company_id.id, 'journal_id': journal.id, 'date': r.get('date'),
                                        'payment_ref': r.get('payment_ref') or r.get('ref') or '/', 'amount': r.get('amount') or 0.0,
                                        'partner_id': partner.id or False, 'ref': r.get('ref') or False})
                    line.move_id.write({'cabinet_sync_endpoint_id': self.id})
                    job.count_created += 1
                    self._map_set('account.bank.statement.line', r['id'], line.id, h, remote_write_date=r.get('write_date'))
            except Exception as exc:  # noqa: BLE001
                job._record_error("ligne de relevé %s" % r.get('payment_ref'), exc)
            self._set_watermark('up_statements', r.get('write_date'))

    def _flow_up_attachments(self, job, client):
        """Pièces jointes (PDF, images) des factures importées → `cabinet.piece` (source « Connecteur client »)."""
        maps = self.env['cabinet.sync.map'].search([('endpoint_id', '=', self.id), ('model', '=', 'account.move'),
                                                    ('direction', '=', 'up')])
        if not maps:
            job.count_read = 0
            return
        local_by_remote = {m.remote_id: m.local_id for m in maps}
        domain = [('res_model', '=', 'account.move'), ('res_id', 'in', list(local_by_remote)),
                  ('mimetype', 'in', ATTACHMENT_MIMETYPES)] + self._since_domain('up_attachments', None)
        records = client.search_read('ir.attachment', domain, ['name', 'mimetype', 'res_id', 'checksum', 'write_date'],
                                     **self._rkw(client), order='id')
        job.count_read = len(records)
        Piece = self.env['cabinet.piece'].sudo().with_context(cabinet_no_auto=True)
        for r in records:
            try:
                with self.env.cr.savepoint():
                    if self._map_get('ir.attachment', remote_id=r['id']):
                        job.count_skipped += 1
                        continue
                    move = self.env['account.move'].browse(local_by_remote[r['res_id']]).exists()
                    data = client.search_read('ir.attachment', [('id', '=', r['id'])], ['datas'], **self._rkw(client))
                    b64 = (data[0].get('datas') if data else '') or ''
                    if not b64:
                        job.count_skipped += 1
                        continue
                    piece = Piece.create({
                        'dossier_id': self.dossier_id.id, 'company_id': self.company_id.id, 'source': 'connector',
                        'state': 'posted', 'move_id': move.id or False, 'period_date': move.date if move else False,
                        'file': b64, 'file_name': r.get('name'), 'checksum': r.get('checksum') or False,
                    })
                    job.count_created += 1
                    self._map_set('ir.attachment', r['id'], piece.id, r.get('checksum'), remote_write_date=r.get('write_date'))
            except Exception as exc:  # noqa: BLE001
                job._record_error("pièce jointe %s" % r.get('name'), exc)
            self._set_watermark('up_attachments', r.get('write_date'))

    # ------------------------------------------------------------------------------------------------------------------
    # Flux descendants
    # ------------------------------------------------------------------------------------------------------------------
    def _remote_accounts_by_code(self, client):
        return {a['code']: a['id'] for a in self._rsearch(client, 'account.account', [], ['code'])}

    def _flow_down_coa(self, job, client):
        company = self.company_id
        Account = self.env['account.account'].sudo().with_company(company)
        accounts = Account.search(Account._check_company_domain(company), order='code')
        job.count_read = len(accounts)
        existing = self._remote_accounts_by_code(client)
        company_vals = {'company_ids': [[6, 0, [self.remote_company_id]]]} if client.major >= 18 else {'company_id': self.remote_company_id}
        for account in accounts:
            if account.code in existing:
                job.count_skipped += 1
                continue
            try:
                rid = client.execute('account.account', 'create', dict({'code': account.code, 'name': account.name,
                                                                        'account_type': account.account_type,
                                                                        'reconcile': account.reconcile}, **company_vals),
                                     **self._rkw(client))
                existing[account.code] = rid
                job.count_created += 1
            except Exception as exc:  # noqa: BLE001
                job._record_error("compte %s" % account.code, exc)

    def _flow_down_taxes(self, job, client):
        company = self.company_id
        taxes = self.env['account.tax'].sudo().search([('company_id', '=', company.id)], order='sequence, id')
        job.count_read = len(taxes)
        existing = {(t['name'], t['type_tax_use']) for t in self._rsearch(client, 'account.tax', [], ['name', 'type_tax_use'])}
        groups = self._rsearch(client, 'account.tax.group', [], ['name'], limit=1)
        rfields = client.fields('account.tax')
        rcompany = client.search_read('res.company', [('id', '=', self.remote_company_id)], ['country_id', 'account_fiscal_country_id'
                                      if 'account_fiscal_country_id' in client.fields('res.company') else 'country_id'])
        country_rid = m2o_id((rcompany[0].get('account_fiscal_country_id') or rcompany[0].get('country_id')) if rcompany else False)
        for tax in taxes:
            if (tax.name, tax.type_tax_use) in existing:
                job.count_skipped += 1
                continue
            vals = {'name': tax.name, 'amount': tax.amount, 'amount_type': tax.amount_type, 'type_tax_use': tax.type_tax_use,
                    'company_id': self.remote_company_id, 'description': tax.description or False}
            if groups:
                vals['tax_group_id'] = groups[0]['id']
            if 'country_id' in rfields and country_rid:
                vals['country_id'] = country_rid
            try:
                client.execute('account.tax', 'create', vals, **self._rkw(client))
                existing.add((tax.name, tax.type_tax_use))
                job.count_created += 1
            except Exception as exc:  # noqa: BLE001
                job._record_error("taxe %s" % tax.name, exc)

    def _flow_down_journals(self, job, client):
        journals = self.env['account.journal'].sudo().search([('company_id', '=', self.company_id.id),
                                                              ('type', 'in', ['sale', 'purchase', 'general', 'bank', 'cash'])])
        job.count_read = len(journals)
        existing = {j['code'] for j in self._rsearch(client, 'account.journal', [], ['code'])}
        for journal in journals:
            if journal.code in existing:
                job.count_skipped += 1
                continue
            try:
                client.execute('account.journal', 'create', {'name': journal.name, 'code': journal.code, 'type': journal.type,
                                                             'company_id': self.remote_company_id}, **self._rkw(client))
                existing.add(journal.code)
                job.count_created += 1
            except Exception as exc:  # noqa: BLE001
                job._record_error("journal %s" % journal.code, exc)

    def _flow_down_partners(self, job, client):
        """Tiers validés par le cabinet : ceux de la société cliente (créés ou corrigés dans la base cabinet)."""
        Partner = self.env['res.partner'].sudo()
        domain = [('company_id', '=', self.company_id.id)]
        wm = self._watermark('down_partners')
        if wm:
            domain.append(('write_date', '>', wm))
        partners = Partner.search(domain, order='id')
        job.count_read = len(partners)
        rfields = client.fields('res.partner')
        for partner in partners:
            vals = {k: (getattr(partner, k) or False) for k in PARTNER_COPY if k in Partner._fields and k in rfields}
            if partner.country_id and 'country_id' in rfields:
                rcountry = client.search_read('res.country', [('code', '=', partner.country_id.code)], ['id'])
                vals['country_id'] = rcountry[0]['id'] if rcountry else False
            h = self._hash(vals)
            try:
                entry = self._map_get('res.partner', local_id=partner.id)
                if entry and entry.hash == h:
                    job.count_skipped += 1
                    continue
                if entry:
                    client.execute('res.partner', 'write', [entry.remote_id], vals, **self._rkw(client))
                    entry.hash = h
                    job.count_updated += 1
                    continue
                remote = []
                if partner.vat:
                    remote = client.search_read('res.partner', [('vat', '=', partner.vat)], ['id'], limit=1, **self._rkw(client))
                if not remote:
                    remote = client.search_read('res.partner', [('name', '=ilike', partner.name), ('parent_id', '=', False)], ['id'],
                                                limit=1, **self._rkw(client))
                if remote:
                    rid = remote[0]['id']
                    client.execute('res.partner', 'write', [rid], vals, **self._rkw(client))
                    job.count_updated += 1
                else:
                    rid = client.execute('res.partner', 'create', dict(vals, company_id=self.remote_company_id), **self._rkw(client))
                    job.count_created += 1
                self._map_set('res.partner', rid, partner.id, h, direction='down')
            except Exception as exc:  # noqa: BLE001
                job._record_error("tiers « %s »" % partner.name, exc)
            self._set_watermark('down_partners', partner.write_date)

    def _flow_down_lock_dates(self, job, client):
        company = self.company_id
        rfields = client.fields('res.company')
        vals = {f: fields.Date.to_string(company[f]) if company[f] else False
                for f in ('fiscalyear_lock_date', 'tax_lock_date', 'sale_lock_date', 'purchase_lock_date')
                if f in rfields and f in company._fields}
        job.count_read = 1
        h = self._hash(vals)
        if (self.watermarks or {}).get('down_lock_dates_hash') == h:
            job.count_skipped = 1
            return
        client.execute('res.company', 'write', [self.remote_company_id], vals, **self._rkw(client))
        job.count_updated = 1
        job._log(_("Dates de verrouillage poussées : %s", ", ".join("%s=%s" % kv for kv in vals.items())))
        marks = dict(self.watermarks or {})
        marks['down_lock_dates_hash'] = h
        self.watermarks = marks

    def _flow_down_od(self, job, client):
        """Écritures d'OD passées par le cabinet (journal divers, non importées) → journal divers du client."""
        Move = self.env['account.move'].sudo()
        domain = [('company_id', '=', self.company_id.id), ('state', '=', 'posted'), ('move_type', '=', 'entry'),
                  ('journal_id.type', '=', 'general'), ('cabinet_sync_endpoint_id', '=', False)]
        wm = self._watermark('down_od')
        if wm:
            domain.append(('write_date', '>', wm))
        if self.since_date:
            domain.append(('date', '>=', self.since_date))
        moves = Move.search(domain, order='date, id')
        job.count_read = len(moves)
        if not moves:
            return
        raccounts = self._remote_accounts_by_code(client)
        rjournals = self._rsearch(client, 'account.journal', [('type', '=', 'general')], ['id', 'code'])
        for move in moves:
            try:
                if self._map_get('account.move', local_id=move.id):
                    job.count_skipped += 1
                    continue
                rjournal = next((j for j in rjournals if j['code'] == move.journal_id.code), None) or (rjournals[0] if rjournals else None)
                if not rjournal:
                    raise ValueError(_("aucun journal divers chez le client"))
                lines = []
                for line in move.line_ids:
                    if line.account_id.code not in raccounts:
                        raise ValueError(_("compte %s absent chez le client (lancer le flux plan comptable)", line.account_id.code))
                    rpartner = self._remote_id('res.partner', line.partner_id.id) if line.partner_id else False
                    lines.append([0, 0, {'account_id': raccounts[line.account_id.code], 'partner_id': rpartner or False,
                                         'name': line.name or '/', 'debit': line.debit, 'credit': line.credit}])
                rid = client.execute('account.move', 'create', {
                    'move_type': 'entry', 'journal_id': rjournal['id'], 'date': fields.Date.to_string(move.date),
                    'ref': "%s (cabinet)" % move.name, 'line_ids': lines}, **self._rkw(client))
                client.execute('account.move', 'action_post', [rid], **self._rkw(client))
                job.count_created += 1
                self._map_set('account.move', rid, move.id, self._hash({'lines': lines}), direction='down')
            except Exception as exc:  # noqa: BLE001
                job._record_error("OD %s" % move.name, exc)
            self._set_watermark('down_od', move.write_date)
