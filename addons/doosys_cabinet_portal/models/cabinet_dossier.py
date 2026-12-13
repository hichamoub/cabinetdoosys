from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class CabinetDossier(models.Model):
    _inherit = 'cabinet.dossier'

    portal_simple_entry = fields.Boolean("Saisie simple au portail", default=True,
                                         help="Le client peut déclarer une vente, un achat ou des frais sans fichier.")
    portal_show_results = fields.Boolean("Afficher le résultat provisoire", default=True)
    portal_user_ids = fields.Many2many('res.users', compute='_compute_portal_user_ids', string="Accès portail")

    def _compute_portal_user_ids(self):
        for dossier in self:
            dossier.portal_user_ids = self.env['res.users'].search([('share', '=', True), ('partner_id', 'child_of', dossier.partner_id.id)])

    # ------------------------------------------------------------------ situation
    def _fy_bounds(self, today=None):
        self.ensure_one()
        today = today or fields.Date.context_today(self)
        end = date(today.year, int(self.fy_last_month), min(self.fy_last_day, 28 if int(self.fy_last_month) == 2 else self.fy_last_day))
        if end < today:
            end = end + relativedelta(years=1)
        start = end - relativedelta(years=1) + relativedelta(days=1)
        return start, end

    def _portal_situation(self):
        """Indicateurs de la situation client (société Odoo du dossier) ; tout en MAD de la société."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        start, end = self._fy_bounds(today)
        res = {'fy_start': start, 'fy_end': end, 'has_company': bool(self.company_id), 'currency': self.company_id.currency_id or self.env.ref('base.MAD')}
        if not self.company_id:
            return res
        Move = self.env['account.move'].sudo().with_company(self.company_id)
        Line = self.env['account.move.line'].sudo().with_company(self.company_id)
        company_dom = [('company_id', '=', self.company_id.id), ('state', '=', 'posted')]

        def total(move_types, extra=None):
            dom = company_dom + [('move_type', 'in', move_types), ('invoice_date', '>=', start), ('invoice_date', '<=', end)] + (extra or [])
            data = Move._read_group(dom, [], ['amount_untaxed_signed:sum'])
            return abs(data[0][0] or 0.0) if data else 0.0

        res['sales'] = total(['out_invoice', 'out_refund'])
        res['purchases'] = total(['in_invoice', 'in_refund'])
        # résultat provisoire : classes 6 et 7 (CGNC) sur l'exercice
        pl = Line._read_group(company_dom[:1] + [('parent_state', '=', 'posted'), ('date', '>=', start), ('date', '<=', end),
                                                 ('account_id.account_type', 'in', ('income', 'income_other', 'expense', 'expense_depreciation', 'expense_direct_cost'))],
                              [], ['balance:sum'])
        res['result'] = -(pl[0][0] or 0.0) if pl else 0.0
        # TVA estimée de la période courante (mois ou trimestre) : taxes collectées - déductibles
        if self.tva_periodicity == 'quarterly':
            p_start = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
        else:
            p_start = today.replace(day=1)
        tax_lines = Line._read_group(company_dom[:1] + [('parent_state', '=', 'posted'), ('date', '>=', p_start), ('date', '<=', today),
                                                        ('tax_line_id', '!=', False)], ['tax_line_id'], ['balance:sum'])
        collected = deductible = 0.0
        for tax, balance in tax_lines:
            if tax.type_tax_use == 'sale':
                collected += -balance
            elif tax.type_tax_use == 'purchase':
                deductible += balance
        res.update(period_start=p_start, vat_collected=collected, vat_deductible=deductible, vat_due=collected - deductible)
        res['overdue_customer'] = Move.search_count(company_dom + [('move_type', '=', 'out_invoice'), ('payment_state', 'in', ('not_paid', 'partial')),
                                                                   ('invoice_date_due', '<', today)])
        res['overdue_supplier'] = Move.search_count(company_dom + [('move_type', '=', 'in_invoice'), ('payment_state', 'in', ('not_paid', 'partial')),
                                                                   ('invoice_date_due', '<', today)])
        return res

    def _portal_fees(self):
        """Honoraires : factures du cabinet (société cabinet) adressées au client."""
        self.ensure_one()
        return self.env['account.move'].sudo().search([
            ('company_id', '=', self.cabinet_company_id.id), ('move_type', '=', 'out_invoice'), ('state', '=', 'posted'),
            ('partner_id', 'child_of', self.partner_id.commercial_partner_id.id)], order='invoice_date desc', limit=12)
