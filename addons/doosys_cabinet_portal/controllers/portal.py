from odoo import _, fields, http
from odoo.exceptions import AccessError, MissingError
from odoo.fields import Domain
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal, pager as portal_pager

PIECE_STATES_LABELS = {'received': "Reçue", 'extracting': "Lecture en cours", 'extracted': "Lue", 'to_validate': "Chez le comptable",
                       'posted': "Comptabilisée", 'rejected': "Rejetée", 'duplicate': "Doublon"}


class CabinetCustomerPortal(CustomerPortal):

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'cabinet_dossier_count' in counters:
            Dossier = request.env['cabinet.dossier']
            values['cabinet_dossier_count'] = Dossier.search_count([]) if Dossier.has_access('read') else 0
        return values

    def _cabinet_dossiers(self):
        return request.env['cabinet.dossier'].search([], order='code')

    def _cabinet_get_dossier(self, dossier_id):
        dossier = request.env['cabinet.dossier'].browse(dossier_id).exists()
        if not dossier:
            raise MissingError(_("Dossier introuvable."))
        dossier.check_access('read')
        return dossier

    def _cabinet_values(self, dossier, page_name):
        values = self._prepare_portal_layout_values()
        values.update({'dossier': dossier, 'dossier_sudo': dossier.sudo(), 'page_name': 'cabinet', 'cabinet_page': page_name,
                       'dossiers': self._cabinet_dossiers(), 'piece_labels': PIECE_STATES_LABELS, 'message': request.params.get('message')})
        return values

    # ------------------------------------------------------------------ accueil / situation
    @http.route(['/my/cabinet'], type='http', auth='user', website=True)
    def portal_cabinet_home(self, **kw):
        dossiers = self._cabinet_dossiers()
        if len(dossiers) == 1:
            return request.redirect(f'/my/cabinet/{dossiers.id}')
        values = self._prepare_portal_layout_values()
        values.update({'dossiers': dossiers, 'page_name': 'cabinet', 'cabinet_page': 'home'})
        return request.render('doosys_cabinet_portal.portal_cabinet_home', values)

    @http.route(['/my/cabinet/<int:dossier_id>'], type='http', auth='user', website=True)
    def portal_cabinet_situation(self, dossier_id, **kw):
        try:
            dossier = self._cabinet_get_dossier(dossier_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        values = self._cabinet_values(dossier, 'situation')
        dossier_sudo = dossier.sudo()
        Piece = request.env['cabinet.piece'].sudo()
        today = fields.Date.context_today(dossier)
        values.update({
            'situation': dossier_sudo._portal_situation(),
            'fees': dossier_sudo._portal_fees(),
            'obligations': request.env['cabinet.obligation'].search([('dossier_id', '=', dossier.id), ('state', 'in', ('todo', 'in_progress')),
                                                                     ('date_deadline', '>=', today)], order='date_deadline', limit=5),
            'pieces_pending': Piece.search_count([('dossier_id', '=', dossier.id), ('state', 'in', ('received', 'extracting', 'extracted', 'to_validate'))]),
            'pieces_recent': Piece.search([('dossier_id', '=', dossier.id)], order='create_date desc', limit=5),
            'missing': Piece._missing_pieces(dossier_sudo),
        })
        return request.render('doosys_cabinet_portal.portal_cabinet_situation', values)

    # ------------------------------------------------------------------ pièces
    @http.route(['/my/cabinet/<int:dossier_id>/pieces', '/my/cabinet/<int:dossier_id>/pieces/page/<int:page>'], type='http', auth='user', website=True)
    def portal_cabinet_pieces(self, dossier_id, page=1, filterby='all', **kw):
        try:
            dossier = self._cabinet_get_dossier(dossier_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        values = self._cabinet_values(dossier, 'pieces')
        Piece = request.env['cabinet.piece'].sudo()
        filters = {'all': {'label': "Toutes", 'domain': []},
                   'pending': {'label': "En cours", 'domain': [('state', 'in', ('received', 'extracting', 'extracted', 'to_validate'))]},
                   'posted': {'label': "Comptabilisées", 'domain': [('state', '=', 'posted')]},
                   'rejected': {'label': "Rejetées", 'domain': [('state', 'in', ('rejected', 'duplicate'))]}}
        filterby = filterby if filterby in filters else 'all'
        domain = Domain([('dossier_id', '=', dossier.id)]) & Domain(filters[filterby]['domain'])
        count = Piece.search_count(domain)
        pager = portal_pager(url=f'/my/cabinet/{dossier.id}/pieces', total=count, page=page, step=20, url_args={'filterby': filterby})
        values.update({'pieces': Piece.search(domain, order='create_date desc', limit=20, offset=pager['offset']), 'pager': pager,
                       'searchbar_filters': filters, 'filterby': filterby,
                       'piece_types': request.env['cabinet.piece.type'].sudo().search([('kind', 'not in', ('fiscal', 'social', 'juridique'))])})
        return request.render('doosys_cabinet_portal.portal_cabinet_pieces', values)

    @http.route(['/my/cabinet/<int:dossier_id>/pieces/upload'], type='http', auth='user', website=True, methods=['POST'], csrf=True)
    def portal_cabinet_pieces_upload(self, dossier_id, type_id=None, period_date=None, note=None, **post):
        try:
            dossier = self._cabinet_get_dossier(dossier_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        files = [f for f in request.httprequest.files.getlist('files') if f and f.filename]
        if not files:
            return request.redirect(f'/my/cabinet/{dossier.id}/pieces?message=no_file')
        ptype = request.env['cabinet.piece.type'].sudo().browse(int(type_id)).exists() if type_id and str(type_id).isdigit() else None
        period = False
        if period_date:
            try:  # <input type="month"> envoie AAAA-MM
                period = fields.Date.to_date(period_date if len(period_date) > 7 else period_date + '-01').replace(day=1)
            except ValueError:
                period = False
        Piece = request.env['cabinet.piece'].sudo()
        created = Piece
        for f in files:
            data = f.read()
            if not data or len(data) > 25 * 1024 * 1024:
                continue
            piece = Piece.with_context(cabinet_no_auto=True).create({
                'dossier_id': dossier.id, 'source': 'portal', 'type_id': ptype.id if ptype else False, 'period_date': period,
                'submitted_by_id': request.env.user.partner_id.id, 'note': (note or '')[:500] or False, 'user_id': dossier.responsable_id.id})
            piece._attach_file(data, f.filename[:120])
            piece._after_receive()
            created |= piece
        if created:
            created.message_subscribe(partner_ids=request.env.user.partner_id.ids)
        return request.redirect(f'/my/cabinet/{dossier.id}/pieces?message=uploaded_{len(created)}')

    @http.route(['/my/cabinet/<int:dossier_id>/pieces/<int:piece_id>/download'], type='http', auth='user', website=True)
    def portal_cabinet_piece_download(self, dossier_id, piece_id, **kw):
        try:
            dossier = self._cabinet_get_dossier(dossier_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        piece = request.env['cabinet.piece'].sudo().browse(piece_id).exists()
        if not piece or piece.dossier_id != dossier or not piece.attachment_id:
            return request.not_found()
        return request.env['ir.binary']._get_stream_from(piece.attachment_id).get_response(as_attachment=True)

    # ------------------------------------------------------------------ saisie simple
    @http.route(['/my/cabinet/<int:dossier_id>/saisie'], type='http', auth='user', website=True, methods=['GET', 'POST'])
    def portal_cabinet_simple_entry(self, dossier_id, **post):
        try:
            dossier = self._cabinet_get_dossier(dossier_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        if not dossier.sudo().portal_simple_entry:
            return request.redirect(f'/my/cabinet/{dossier.id}')
        values = self._cabinet_values(dossier, 'saisie')
        kinds = [('vente', "Une vente (facture émise)"), ('achat', "Un achat (facture reçue)"), ('frais', "Des frais (ticket, note)")]
        values.update({'kinds': kinds, 'rates': [20, 14, 10, 7, 0], 'error': {}, 'values': post})
        if request.httprequest.method == 'POST':
            error = {}
            kind = post.get('kind') if post.get('kind') in dict(kinds) else None
            if not kind:
                error['kind'] = True
            if not post.get('partner_name'):
                error['partner_name'] = True
            try:
                total = float((post.get('amount_total') or '0').replace(' ', '').replace(',', '.'))
                if total <= 0:
                    error['amount_total'] = True
            except ValueError:
                total = 0.0
                error['amount_total'] = True
            try:
                rate = float(post.get('tax_rate') or 0)
            except ValueError:
                rate = 0.0
            try:
                entry_date = fields.Date.to_date(post.get('date')) if post.get('date') else fields.Date.context_today(dossier)
            except ValueError:
                entry_date = fields.Date.context_today(dossier)
            if error:
                values['error'] = error
                return request.render('doosys_cabinet_portal.portal_cabinet_simple_entry', values)
            ptype = request.env['cabinet.piece.type'].sudo().search([('kind', '=', kind)], limit=1)
            untaxed = round(total / (1 + rate / 100), 2) if rate else total
            piece = request.env['cabinet.piece'].sudo().with_context(cabinet_no_auto=True).create({
                'dossier_id': dossier.id, 'source': 'portal', 'type_id': ptype.id, 'period_date': entry_date.replace(day=1),
                'submitted_by_id': request.env.user.partner_id.id, 'user_id': dossier.responsable_id.id,
                'ext_partner_name': post.get('partner_name')[:120], 'ext_number': (post.get('reference') or '')[:60] or False,
                'ext_date': entry_date, 'ext_amount_total': total, 'ext_amount_untaxed': untaxed, 'ext_amount_tax': round(total - untaxed, 2),
                'ext_tax_rate': rate, 'confidence': 1.0, 'engine': False, 'state': 'extracted',
                'note': _("Saisie simple au portail par %s. %s", request.env.user.name, (post.get('note') or '')[:400]),
            })
            f = request.httprequest.files.get('file')
            if f and f.filename:
                piece._attach_file(f.read(), f.filename[:120])
                piece.checksum = __import__('hashlib').sha256(bytes(piece.attachment_id.raw)).hexdigest()
            piece._match_partner()
            if ptype.auto_propose:
                piece.action_propose()
            piece.message_subscribe(partner_ids=request.env.user.partner_id.ids)
            return request.redirect(f'/my/cabinet/{dossier.id}/pieces?message=entry_ok')
        return request.render('doosys_cabinet_portal.portal_cabinet_simple_entry', values)

    # ------------------------------------------------------------------ échéances et documents
    @http.route(['/my/cabinet/<int:dossier_id>/echeances'], type='http', auth='user', website=True)
    def portal_cabinet_obligations(self, dossier_id, **kw):
        try:
            dossier = self._cabinet_get_dossier(dossier_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        values = self._cabinet_values(dossier, 'echeances')
        today = fields.Date.context_today(dossier)
        Obl = request.env['cabinet.obligation']
        values.update({
            'upcoming': Obl.search([('dossier_id', '=', dossier.id), ('state', 'in', ('todo', 'in_progress'))], order='date_deadline', limit=40),
            'done': Obl.search([('dossier_id', '=', dossier.id), ('state', 'in', ('done', 'paid'))], order='date_deadline desc', limit=40),
            'today': today,
        })
        return request.render('doosys_cabinet_portal.portal_cabinet_obligations', values)

    @http.route(['/my/cabinet/<int:dossier_id>/documents'], type='http', auth='user', website=True)
    def portal_cabinet_documents(self, dossier_id, **kw):
        try:
            dossier = self._cabinet_get_dossier(dossier_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        values = self._cabinet_values(dossier, 'documents')
        obligations = request.env['cabinet.obligation'].search([('dossier_id', '=', dossier.id), ('attachment_ids', '!=', False)], order='date_deadline desc')
        values['documents'] = [(obl, att) for obl in obligations for att in obl.sudo().attachment_ids]
        return request.render('doosys_cabinet_portal.portal_cabinet_documents', values)

    @http.route(['/my/cabinet/<int:dossier_id>/documents/<int:attachment_id>'], type='http', auth='user', website=True)
    def portal_cabinet_document_download(self, dossier_id, attachment_id, **kw):
        try:
            dossier = self._cabinet_get_dossier(dossier_id)
        except (AccessError, MissingError):
            return request.redirect('/my')
        obligations = request.env['cabinet.obligation'].sudo().search([('dossier_id', '=', dossier.id), ('attachment_ids', 'in', [attachment_id])])
        if not obligations:
            return request.not_found()
        att = request.env['ir.attachment'].sudo().browse(attachment_id)
        return request.env['ir.binary']._get_stream_from(att).get_response(as_attachment=True)
