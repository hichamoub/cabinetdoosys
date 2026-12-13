import calendar
from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

PERIODICITIES = [('monthly', "Mensuelle"), ('quarterly', "Trimestrielle"), ('annual', "Annuelle")]
MONTHS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _end_of_month(d):
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


class CabinetObligationType(models.Model):
    _name = 'cabinet.obligation.type'
    _description = "Type d'obligation (fiscale, sociale, juridique, comptable)"
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, help="Code stable (TVA_M, IS_LIASSE…), utilisé par les agents et les déclarations.")
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    category = fields.Selection([('fiscal', "Fiscal"), ('social', "Social"), ('juridique', "Juridique"), ('compta', "Comptable")],
                                required=True, default='fiscal')
    authority = fields.Char("Organisme", help="DGI, CNSS, tribunal de commerce…")
    description = fields.Text(translate=True)
    periodicity = fields.Selection(PERIODICITIES, required=True, default='monthly')
    annual_basis = fields.Selection([('fy', "Exercice du dossier"), ('calendar', "Année civile")], default='fy',
                                    help="Pour les obligations annuelles et les trimestres (acomptes IS alignés sur l'exercice).")
    deadline_day = fields.Integer("Jour limite", default=0,
                                  help="Jour du mois de l'échéance ; 0 = dernier jour du mois.")
    deadline_month_offset = fields.Integer("Mois après la période", default=1,
                                           help="Nombre de mois entre la fin de la période et le mois de l'échéance.")
    applies_regime = fields.Selection([('all', "Tous"), ('is', "IS"), ('ir', "IR (personnes physiques)")], default='all',
                                      required=True, string="Régime concerné")
    applies_tva = fields.Selection([('any', "Indifférent"), ('monthly', "TVA mensuelle"), ('quarterly', "TVA trimestrielle"),
                                    ('subject', "Assujetti (mensuel ou trimestriel)")], default='any', required=True,
                                   string="Condition TVA")
    requires_employees = fields.Boolean("Seulement si salariés")
    create_task = fields.Boolean("Créer une tâche", default=True,
                                 help="Crée une tâche dans le projet du dossier pour chaque échéance générée.")
    task_days_before = fields.Integer("Tâche : jours avant l'échéance", default=10)
    declaration_action_xmlid = fields.Char("Action de déclaration",
                                           help="Identifiant externe de l'assistant Odoo qui produit la déclaration (modules fiscaux).")

    _code_uniq = models.Constraint('UNIQUE(code)', "Le code du type d'obligation doit être unique.")

    # ------------------------------------------------------------------ conditions
    def _matches(self, dossier):
        self.ensure_one()
        if self.applies_regime != 'all' and dossier.regime != self.applies_regime:
            return False
        if self.applies_tva == 'subject' and dossier.tva_periodicity not in ('monthly', 'quarterly'):
            return False
        if self.applies_tva in ('monthly', 'quarterly') and dossier.tva_periodicity != self.applies_tva:
            return False
        if self.requires_employees and not dossier.has_employees:
            return False
        return True

    # ------------------------------------------------------------------ périodes
    def _deadline(self, period_end):
        d = period_end + relativedelta(months=self.deadline_month_offset)
        if self.deadline_day <= 0:
            return _end_of_month(d)
        return d.replace(day=min(self.deadline_day, calendar.monthrange(d.year, d.month)[1]))

    def _periods(self, dossier, date_from, date_to):
        """Périodes (start, end, deadline, label) dont la fin est >= date_from et l'échéance <= date_to."""
        self.ensure_one()
        fy_month = int(dossier.fy_last_month)
        fy_day = dossier.fy_last_day
        periods = []
        if self.periodicity == 'monthly':
            cur = date_from.replace(day=1)
            while True:
                end = _end_of_month(cur)
                dl = self._deadline(end)
                if dl > date_to:
                    break
                periods.append((cur, end, dl, f"{MONTHS_FR[cur.month - 1]} {cur.year}"))
                cur = cur + relativedelta(months=1)
        elif self.periodicity == 'quarterly':
            # trimestres civils, ou alignés sur l'exercice (acomptes IS)
            if self.annual_basis == 'fy':
                fy_start_month = fy_month % 12 + 1
            else:
                fy_start_month = 1
            # premier trimestre contenant date_from
            offset = (date_from.month - fy_start_month) % 3
            cur = (date_from - relativedelta(months=offset)).replace(day=1)
            while True:
                end = _end_of_month(cur + relativedelta(months=2))
                dl = self._deadline(end)
                if dl > date_to:
                    break
                if end >= date_from:
                    q = ((cur.month - fy_start_month) % 12) // 3 + 1
                    periods.append((cur, end, dl, f"T{q} {end.year}" if fy_start_month == 1 else f"Acompte {q} exercice {end.year}"))
                cur = cur + relativedelta(months=3)
        else:  # annual
            if self.annual_basis == 'calendar':
                fy_month, fy_day = 12, 31
            year = date_from.year - 1
            while True:
                end = date(year, fy_month, min(fy_day, calendar.monthrange(year, fy_month)[1]))
                start = end - relativedelta(years=1) + relativedelta(days=1)
                dl = self._deadline(end)
                if dl > date_to:
                    break
                if end >= date_from:
                    label = f"Exercice {end.year}" if (fy_month, fy_day) != (12, 31) or self.annual_basis == 'fy' else f"Année {end.year}"
                    periods.append((start, end, dl, label))
                year += 1
        return periods

    @api.depends('name', 'code')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"[{rec.code}] {rec.name}" if rec.code else rec.name
