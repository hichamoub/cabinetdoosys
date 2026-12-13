# -*- coding: utf-8 -*-
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.xml_generator import XmlGenerator


class DeclarationIsWizard(models.TransientModel):
    _name = 'declaration.is.wizard'
    _description = 'Assistant de Déclaration IS'

    company_id = fields.Many2one(
        'res.company', string='Société', required=True, default=lambda self: self.env.company)
    identifiant_fiscal = fields.Char(related='company_id.partner_id.ma_if', string='Identifiant fiscal (IF)')
    date_debut_n = fields.Date(string='Date de début N', required=True)
    date_fin_n = fields.Date(string='Date de fin N', required=True)
    date_debut_n1 = fields.Date(string='Date début N-1', compute='_compute_periode_n1')
    date_fin_n1 = fields.Date(string='Date fin N-1', compute='_compute_periode_n1')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        company = self.env['res.company'].browse(res.get('company_id')) or self.env.company
        date_from, date_to = self.env['balance.doosys.cgnc'].last_closed_fiscal_year(company)
        res.setdefault('date_debut_n', date_from)
        res.setdefault('date_fin_n', date_to)
        return res

    @api.onchange('company_id')
    def _onchange_company_id(self):
        if self.company_id:
            self.date_debut_n, self.date_fin_n = self.env['balance.doosys.cgnc'].last_closed_fiscal_year(
                self.company_id)

    @api.depends('date_debut_n', 'date_fin_n')
    def _compute_periode_n1(self):
        for rec in self:
            rec.date_debut_n1 = rec.date_debut_n and rec.date_debut_n - relativedelta(years=1)
            rec.date_fin_n1 = rec.date_fin_n and rec.date_fin_n - relativedelta(years=1)

    @api.constrains('date_debut_n', 'date_fin_n')
    def _check_dates(self):
        for rec in self:
            if rec.date_fin_n < rec.date_debut_n:
                raise UserError("La date de fin doit être postérieure à la date de début.")

    def action_generer_declaration(self):
        self.ensure_one()
        if not self.company_id.partner_id.ma_if:
            raise UserError(
                "L'Identifiant Fiscal (IF) de la société « %s » n'est pas renseigné "
                "(fiche contact de la société, onglet identifiants marocains)." % self.company_id.name)

        gen = XmlGenerator(
            env=self.env, company=self.company_id,
            date_debut_n=self.date_debut_n, date_fin_n=self.date_fin_n)
        zip_data = gen.build()
        xml_filename = gen.xml_filename
        zip_filename = xml_filename.replace('.xml', '.zip')

        attachment = self.env['ir.attachment'].create({
            'name': zip_filename,
            'type': 'binary',
            'raw': zip_data,
            'res_model': 'declaration.is.history',
            'mimetype': 'application/zip',
        })
        history = self.env['declaration.is.history'].create({
            'company_id': self.company_id.id,
            'annee_exercice': str(self.date_fin_n.year),
            'date_debut': self.date_debut_n,
            'date_fin': self.date_fin_n,
            'date_generation': fields.Date.today(),
            'statut': 'generated',
            'xml_filename': xml_filename,
            'zip_attachment_id': attachment.id,
        })
        attachment.res_id = history.id

        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%d?download=true' % attachment.id,
            'target': '_self',
        }
