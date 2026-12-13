from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    # Noms conservés tels quels (lus par rapport_9421 et par les données existantes).
    x_num_cin = fields.Char("N° CIN", groups="hr.group_hr_user", tracking=True)
    x_num_fiscal = fields.Char(
        "N° identification fiscale", groups="hr.group_hr_user", tracking=True
    )
    x_num_cnss = fields.Char("N° CNSS", groups="hr.group_hr_user", tracking=True)
