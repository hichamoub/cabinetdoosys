import base64
import hashlib
import json
import logging
import re
from datetime import date

import requests

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.mimetypes import guess_mimetype

_logger = logging.getLogger(__name__)

SOURCES = [('manual', "Saisie cabinet"), ('portal', "Portail client"), ('mail', "E-mail"), ('telegram', "Telegram"),
           ('scan', "Scan"), ('api', "API / agent"), ('connector', "Connecteur client")]
STATES = [('received', "Reçue"), ('extracting', "Extraction…"), ('extracted', "Extraite"), ('to_validate', "À valider"),
          ('posted', "Comptabilisée"), ('rejected', "Rejetée"), ('duplicate', "Doublon")]
KIND_TO_MOVE = {'achat': 'in_invoice', 'vente': 'out_invoice'}


class CabinetPiece(models.Model):
    _name = 'cabinet.piece'
    _description = "Pièce comptable reçue"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc, id desc'

    name = fields.Char(required=True, default=lambda self: _("Nouvelle pièce"), copy=False)
    dossier_id = fields.Many2one('cabinet.dossier', required=True, ondelete='restrict', index=True, tracking=True)
    company_id = fields.Many2one('res.company', string="Société cliente", compute='_compute_company_id', store=True, readonly=False)
    cabinet_company_id = fields.Many2one(related='dossier_id.cabinet_company_id', store=True)
    type_id = fields.Many2one('cabinet.piece.type', string="Type", tracking=True)
    kind = fields.Selection(related='type_id.kind', store=True)
    source = fields.Selection(SOURCES, required=True, default='manual', tracking=True)
    state = fields.Selection(STATES, default='received', required=True, tracking=True, index=True)
    user_id = fields.Many2one('res.users', string="Collaborateur", default=lambda self: self.env.user, tracking=True)
    submitted_by_id = fields.Many2one('res.partner', string="Déposée par", help="Contact client ayant déposé la pièce.")

    # fichier
    attachment_id = fields.Many2one('ir.attachment', string="Fichier", ondelete='set null', copy=False)
    file = fields.Binary(related='attachment_id.raw', readonly=False, string="Document")
    file_name = fields.Char(related='attachment_id.name', readonly=False, string="Nom du fichier")
    mimetype = fields.Char(related='attachment_id.mimetype')
    checksum = fields.Char("Empreinte", index=True, copy=False)
    duplicate_of_id = fields.Many2one('cabinet.piece', string="Doublon de", copy=False)
    nextcloud_path = fields.Char("Chemin Nextcloud", copy=False)

    # période et extraction
    period_date = fields.Date("Période (mois)", help="Mois comptable de rattachement.")
    engine = fields.Selection([('tesseract', "Tesseract"), ('llm', "LLM"), ('tesseract+llm', "Tesseract + LLM")],
                              string="Moteur utilisé", copy=False)
    llm_model = fields.Char("Modèle LLM", copy=False)
    confidence = fields.Float("Confiance", digits=(3, 2), copy=False)
    ext_partner_name = fields.Char("Tiers (extrait)")
    ext_ice = fields.Char("ICE (extrait)")
    ext_if = fields.Char("IF (extrait)")
    ext_number = fields.Char("N° de pièce (extrait)")
    ext_date = fields.Date("Date (extraite)")
    ext_due_date = fields.Date("Échéance (extraite)")
    ext_amount_untaxed = fields.Monetary("HT (extrait)", currency_field='currency_id')
    ext_amount_tax = fields.Monetary("TVA (extraite)", currency_field='currency_id')
    ext_amount_total = fields.Monetary("TTC (extrait)", currency_field='currency_id')
    ext_tax_rate = fields.Float("Taux TVA (extrait)")
    ext_currency = fields.Char("Devise (extraite)")
    ext_json = fields.Json("Extraction brute", copy=False)
    ext_text = fields.Text("Texte OCR", copy=False)
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.ref('base.MAD').id)

    # proposition
    partner_id = fields.Many2one('res.partner', string="Tiers", tracking=True)
    partner_match = fields.Selection([('ice', "ICE"), ('if', "IF"), ('name', "Nom"), ('memory', "Mémoire"), ('none', "Non reconnu")],
                                     string="Reconnaissance du tiers", copy=False)
    move_id = fields.Many2one('account.move', string="Écriture / facture", copy=False, tracking=True)
    move_state = fields.Selection(related='move_id.state')
    proposal_note = fields.Text("Note de proposition", copy=False)
    rejection_reason = fields.Char("Motif de rejet", copy=False)
    note = fields.Text("Note")

    # ------------------------------------------------------------------ calculs
    @api.depends('dossier_id')
    def _compute_company_id(self):
        for piece in self:
            piece.company_id = piece.dossier_id.company_id

    @api.depends('name', 'dossier_id.code')
    def _compute_display_name(self):
        for piece in self:
            piece.display_name = f"[{piece.dossier_id.code}] {piece.name}" if piece.dossier_id else piece.name

    # ------------------------------------------------------------------ cycle de vie
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == _("Nouvelle pièce"):
                vals['name'] = self.env['ir.sequence'].next_by_code('cabinet.piece') or _("Nouvelle pièce")
        files = [(vals.pop('file', None), vals.pop('file_name', None)) if not vals.get('attachment_id') else (None, None) for vals in vals_list]
        pieces = super().create(vals_list)
        for piece, (data, fname) in zip(pieces, files):
            if data:
                piece._attach_file(data, fname or piece.name)
            if not self.env.context.get('cabinet_no_auto'):
                piece._after_receive()
        return pieces

    def _attach_file(self, b64_data, filename):
        self.ensure_one()
        raw = base64.b64decode(b64_data) if isinstance(b64_data, str) else bytes(b64_data)
        att = self.env['ir.attachment'].create({
            'name': filename, 'raw': raw, 'res_model': self._name, 'res_id': self.id,
            'mimetype': guess_mimetype(raw), 'company_id': self.cabinet_company_id.id,
        })
        self.attachment_id = att
        return att

    def _after_receive(self):
        """À la réception : empreinte, dédoublonnage, archivage Nextcloud, extraction (asynchrone)."""
        self.ensure_one()
        if not self.attachment_id:
            return
        self.checksum = hashlib.sha256(bytes(self.attachment_id.raw or b'')).hexdigest()
        dup = self.search([('checksum', '=', self.checksum), ('dossier_id', '=', self.dossier_id.id), ('id', '!=', self.id),
                           ('state', '!=', 'duplicate')], limit=1)
        if dup:
            self.write({'state': 'duplicate', 'duplicate_of_id': dup.id})
            self.message_post(body=_("Doublon de la pièce %s.", dup.display_name))
            return
        if not self.type_id:
            self.type_id = self.env['cabinet.piece.type'].search([('kind', '=', 'achat')], limit=1)
        params = self.env['ir.config_parameter'].sudo()
        if params.get_bool('doo6.pieces.archive_on_receive', True):
            self.with_delay(description=f"Archivage Nextcloud {self.name}", channel='root.cabinet').action_archive_nextcloud()
        if params.get_bool('doo6.pieces.extract_on_receive', True) and self._engine() != 'none':
            self.state = 'extracting'
            self.with_delay(description=f"Extraction {self.name}", channel='root.cabinet').action_extract()

    # ------------------------------------------------------------------ extraction
    def _engine(self):
        self.ensure_one()
        forced = self.env['ir.config_parameter'].sudo().get_str('doo6.pieces.engine')
        return forced or (self.type_id.engine if self.type_id else 'tesseract')

    @api.model
    def _ocr_url(self):
        return self.env['ir.config_parameter'].sudo().get_str('doo6.ocr_url') or 'http://ocr:8020'

    def action_extract(self):
        """Appelle le service cabinet-ocr et renseigne les champs extraits."""
        for piece in self:
            if not piece.attachment_id:
                raise UserError(_("La pièce %s n'a pas de fichier.", piece.display_name))
            engine = piece._engine()
            if engine == 'none':
                piece.state = 'extracted'
                continue
            try:
                resp = requests.post(f"{self._ocr_url()}/extract", timeout=180,
                                     files={'file': (piece.attachment_id.name, bytes(piece.attachment_id.raw), piece.attachment_id.mimetype)},
                                     data={'engine': engine})
                resp.raise_for_status()
                result = resp.json()
            except requests.RequestException as exc:
                piece.write({'state': 'received'})
                piece.message_post(body=_("Extraction impossible (%s). Réessayer plus tard.", exc))
                _logger.warning("cabinet-ocr indisponible pour %s : %s", piece.name, exc)
                continue
            piece._apply_extraction(result, engine)
            if piece.type_id.auto_propose and piece.kind in KIND_TO_MOVE:
                piece.action_propose()
        return True

    def _apply_extraction(self, result, engine):
        self.ensure_one()
        f = result.get('fields') or {}
        llm = result.get('fields_llm') or {}
        conf = llm.get('confiance')
        if conf is None:
            conf = result.get('ocr_confidence') or 0.0
        vals = {
            'engine': engine, 'llm_model': result.get('llm_model'), 'confidence': float(conf or 0),
            'ext_json': result, 'ext_text': (result.get('text') or '')[:20000], 'state': 'extracted',
            'ext_partner_name': f.get('partner_name') or f.get('partner_name_devine'),
            'ext_ice': f.get('partner_ice'), 'ext_if': f.get('partner_if'), 'ext_number': f.get('numero'),
            'ext_date': self._parse_date(f.get('date')), 'ext_due_date': self._parse_date(f.get('echeance')),
            'ext_amount_untaxed': f.get('montant_ht') or 0.0, 'ext_amount_tax': f.get('tva') or 0.0,
            'ext_amount_total': f.get('montant_ttc') or 0.0, 'ext_tax_rate': f.get('taux_tva') or 0.0,
            'ext_currency': f.get('devise'),
        }
        # type de pièce détecté par le LLM
        detected = llm.get('type_piece')
        if detected and (not self.type_id or self.type_id.kind == 'achat'):
            ptype = self.env['cabinet.piece.type'].search([('kind', '=', detected)], limit=1)
            if ptype:
                vals['type_id'] = ptype.id
        if vals['ext_date'] and not self.period_date:
            vals['period_date'] = vals['ext_date'].replace(day=1)
        self.write(vals)
        self._match_partner()

    @staticmethod
    def _parse_date(value):
        if not value or not isinstance(value, str):
            return False
        m = re.match(r'^(\d{4})-(\d{2})-(\d{2})', value)
        if not m:
            return False
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return False

    def _match_partner(self):
        """Reconnaît le tiers : ICE, puis IF, puis nom (société cliente puis base entière)."""
        Partner = self.env['res.partner']
        for piece in self:
            partner, how = Partner, 'none'
            if piece.ext_ice:
                partner = Partner.search([('ma_ice', '=', piece.ext_ice)], limit=1)
                how = 'ice'
            if not partner and piece.ext_if:
                partner = Partner.search([('ma_if', '=', piece.ext_if)], limit=1)
                how = 'if'
            if not partner and piece.ext_partner_name:
                partner = Partner.search([('is_company', '=', True), ('name', 'ilike', piece.ext_partner_name[:30])], limit=1)
                how = 'name'
            piece.write({'partner_id': partner.id if partner else False, 'partner_match': how if partner else 'none'})

    # ------------------------------------------------------------------ proposition et validation
    def action_propose(self):
        """Crée la facture brouillon (fournisseur ou client) dans la société du client, avec la mémoire d'imputation."""
        for piece in self:
            if piece.move_id:
                continue
            if not piece.company_id:
                piece.write({'state': 'to_validate', 'proposal_note': _("Le dossier n'a pas de société Odoo : écriture à saisir à la main.")})
                continue
            move_type = piece.type_id.move_type or KIND_TO_MOVE.get(piece.kind)
            if not move_type or move_type == 'entry':
                piece.state = 'to_validate'
                continue
            Move = self.env['account.move'].with_company(piece.company_id)
            if not piece.partner_id and piece.ext_partner_name:
                piece.partner_id = piece._create_partner_from_extraction(move_type)
                piece.partner_match = 'name'
                piece.message_post(body=_("Tiers créé depuis la pièce : %s", piece.partner_id.name))
            memory = self.env['cabinet.piece.memory']._recall(piece.partner_id, piece.company_id, move_type) if piece.partner_id else None
            line_vals = piece._proposed_line(move_type, memory)
            move = Move.create({
                'move_type': move_type, 'partner_id': piece.partner_id.id, 'invoice_date': piece.ext_date or False,
                'invoice_date_due': piece.ext_due_date or False, 'ref': piece.ext_number or False,
                'invoice_origin': piece.display_name, 'invoice_line_ids': [(0, 0, line_vals)] if line_vals else [],
            })
            if piece.attachment_id:
                piece.attachment_id.copy({'res_model': 'account.move', 'res_id': move.id})
            notes = [piece.proposal_note.strip()] if piece.proposal_note else []
            if memory:
                notes.append(_("Imputation reprise de la mémoire du tiers (%d utilisations).", memory.use_count))
            if piece.ext_amount_total and move.amount_total and abs(move.amount_total - piece.ext_amount_total) > 0.5:
                notes.append(_("Écart TTC : extrait %.2f, facture %.2f.", piece.ext_amount_total, move.amount_total))
            if piece.confidence < 0.6:
                notes.append(_("Confiance d'extraction faible (%.0f %%) : vérifier chaque champ.", piece.confidence * 100))
            piece.write({'move_id': move.id, 'state': 'to_validate', 'proposal_note': "\n".join(notes)})
        return True

    def _create_partner_from_extraction(self, move_type):
        """Crée le tiers extrait ; un ICE invalide (clé de contrôle) n'est pas bloquant : il est consigné dans la pièce."""
        self.ensure_one()
        vals = {'name': self.ext_partner_name, 'is_company': True, 'country_id': self.env.ref('base.ma').id,
                'ma_if': self.ext_if or False,
                'supplier_rank': 1 if move_type.startswith('in_') else 0, 'customer_rank': 0 if move_type.startswith('in_') else 1}
        Partner = self.env['res.partner']
        if self.ext_ice:
            try:
                with self.env.cr.savepoint():
                    return Partner.create({**vals, 'ma_ice': self.ext_ice})
            except ValidationError:
                self.proposal_note = (self.proposal_note or '') + _("ICE extrait « %s » invalide (clé de contrôle) : non repris sur le tiers.\n", self.ext_ice)
        return Partner.create(vals)

    def _proposed_line(self, move_type, memory):
        self.ensure_one()
        vals = {'name': self.ext_partner_name or self.name, 'quantity': 1.0,
                'price_unit': self.ext_amount_untaxed or self.ext_amount_total or 0.0}
        if memory:
            vals.update({'account_id': memory.account_id.id, 'tax_ids': [(6, 0, memory.tax_ids.ids)]})
            if memory.product_id:
                vals['product_id'] = memory.product_id.id
            if memory.label:
                vals['name'] = memory.label
            return vals
        # taxe par taux extrait
        if self.ext_tax_rate:
            tax = self.env['account.tax'].with_company(self.company_id).search([
                ('company_id', '=', self.company_id.id), ('amount', '=', self.ext_tax_rate),
                ('type_tax_use', '=', 'purchase' if move_type.startswith('in_') else 'sale')], limit=1)
            if tax:
                vals['tax_ids'] = [(6, 0, tax.ids)]
        return vals

    def action_validate(self):
        """Valide la proposition : comptabilise la facture et mémorise l'imputation."""
        for piece in self:
            if piece.move_id and piece.move_id.state == 'draft':
                piece.move_id.action_post()
            if piece.move_id and piece.partner_id:
                for line in piece.move_id.invoice_line_ids.filtered('account_id')[:1]:
                    self.env['cabinet.piece.memory']._learn(piece.partner_id, piece.company_id, piece.move_id.move_type, line)
            piece.write({'state': 'posted'})
        return True

    def action_reject(self):
        for piece in self:
            if piece.move_id and piece.move_id.state == 'draft':
                piece.move_id.button_cancel()
            piece.write({'state': 'rejected'})
        return True

    def action_reset(self):
        self.write({'state': 'received', 'rejection_reason': False})
        return True

    def action_reextract(self):
        self.write({'state': 'extracting'})
        return self.action_extract()

    def action_open_move(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': self.move_id.id, 'views': [(False, 'form')],
                'context': {'allowed_company_ids': self.company_id.ids} if self.company_id else {}}

    # ------------------------------------------------------------------ Nextcloud
    @api.model
    def _nextcloud_storage(self):
        code = self.env['ir.config_parameter'].sudo().get_str('doo6.pieces.storage_code')
        if not code:
            return self.env['fs.storage']
        return self.env['fs.storage'].sudo().search([('code', '=', code)], limit=1)

    def action_archive_nextcloud(self):
        """Dépose une copie du fichier dans le dossier Nextcloud du client : <dossier>/<AAAA>/<MM>/<type>/<fichier>."""
        storage = self._nextcloud_storage()
        if not storage:
            return False
        fs = storage.fs
        for piece in self.filtered(lambda p: p.attachment_id and not p.nextcloud_path):
            root = (piece.dossier_id.nextcloud_folder or f"Clients/{piece.dossier_id.code} {piece.dossier_id.name}").strip('/')
            period = piece.period_date or fields.Date.context_today(self)
            sub = piece.type_id.nextcloud_subfolder or (piece.type_id.code if piece.type_id else 'autres')
            folder = f"{root}/{period.year}/{period.month:02d}/{sub}"
            path = f"{folder}/{piece.name} - {piece.attachment_id.name}"
            try:
                fs.makedirs(folder, exist_ok=True)
                fs.pipe_file(path, bytes(piece.attachment_id.raw))
                piece.nextcloud_path = path
            except Exception as exc:  # noqa: BLE001 - journalisé, la pièce reste exploitable
                _logger.warning("Archivage Nextcloud impossible pour %s : %s", piece.name, exc)
                piece.message_post(body=_("Archivage Nextcloud impossible : %s", exc))
        return True

    # ------------------------------------------------------------------ passerelle mail
    @api.model
    def message_new(self, msg_dict, custom_values=None):
        """Une pièce par pièce jointe reçue sur l'alias du dossier ; le corps du mail devient la note."""
        custom_values = dict(custom_values or {})
        dossier = self.env['cabinet.dossier'].browse(custom_values.get('dossier_id'))
        attachments = [a for a in msg_dict.get('attachments') or [] if not (a.fname or '').lower().endswith(('.p7s', '.asc'))]
        sender = self.env['res.partner'].search([('email', '=ilike', (msg_dict.get('email_from') or '').split('<')[-1].strip('> '))], limit=1)
        base_vals = {'dossier_id': dossier.id, 'source': 'mail', 'submitted_by_id': sender.id,
                     'note': (msg_dict.get('subject') or '')[:200]}
        first = None
        for att in attachments:
            data = att.content if isinstance(att.content, bytes) else (att.content or '').encode()
            piece = super().message_new(msg_dict, custom_values={**base_vals, 'name': _("Nouvelle pièce")})
            piece._attach_file(data, att.fname or 'piece')
            piece._after_receive()
            first = first or piece
        if first is None:
            first = super().message_new(msg_dict, custom_values={**base_vals, 'name': _("Nouvelle pièce")})
            first.message_post(body=_("E-mail reçu sans pièce jointe."))
        return first

    # ------------------------------------------------------------------ pièces manquantes
    @api.model
    def _missing_pieces(self, dossiers, months_back=3):
        """Pour chaque dossier et chaque mois passé, les types « attendus chaque mois » sans pièce."""
        from dateutil.relativedelta import relativedelta
        expected = self.env['cabinet.piece.type'].search([('expected_monthly', '=', True)])
        today = fields.Date.context_today(self).replace(day=1)
        months = [today - relativedelta(months=i) for i in range(1, months_back + 1)]
        missing = []
        for dossier in dossiers:
            for month in months:
                if month < dossier.date_start.replace(day=1):
                    continue
                for ptype in expected:
                    if not self.search_count([('dossier_id', '=', dossier.id), ('type_id', '=', ptype.id), ('period_date', '=', month),
                                              ('state', 'not in', ('rejected', 'duplicate'))]):
                        missing.append({'dossier': dossier, 'month': month, 'type': ptype})
        return missing

    @api.model
    def _cron_missing_pieces(self):
        """Hebdomadaire : une activité par dossier listant les pièces manquantes (base des relances)."""
        dossiers = self.env['cabinet.dossier'].search([('active', '=', True)])
        missing = self._missing_pieces(dossiers)
        by_dossier = {}
        for m in missing:
            by_dossier.setdefault(m['dossier'], []).append(m)
        for dossier, items in by_dossier.items():
            lines = "".join(f"<li>{m['type'].name} — {m['month'].strftime('%m/%Y')}</li>" for m in items)
            dossier.activity_schedule('mail.mail_activity_data_todo', user_id=(dossier.responsable_id or self.env.user).id,
                                      summary=_("Pièces manquantes (%d)", len(items)), note=f"<ul>{lines}</ul>")
        _logger.info("Pièces manquantes : %d dossier(s) concerné(s)", len(by_dossier))
        return True
