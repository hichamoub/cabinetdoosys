# Script odoo shell (rendu réel) : crée une société l10n_ma, 3 factures fournisseurs (20 %, 10 %, exonéré),
# un paiement, lance l'assistant et écrit le XML dans /tmp/declaration_tva_exemple.xml.
# Usage : docker exec -i doo6-demo-odoo odoo shell -d port_e --http-port=8569 --gevent-port=8572 --no-http < scripts/declaration_tva_shell_exemple.py
# Tout est annulé (rollback) à la fin : rien n'est écrit dans la base.
import base64, io, zipfile
from odoo import Command

env = env  # noqa
ma = env.ref('base.ma')
company = env['res.company'].create({'name': 'Société Exemple TVA', 'country_id': ma.id, 'currency_id': env.ref('base.MAD').id})
env['account.chart.template'].try_loading('ma', company, install_demo=False)
company.partner_id.ma_if = '12345678'
env = env(context=dict(env.context, allowed_company_ids=[company.id]))
CT = env['account.chart.template'].with_company(company)
tax20, tax10 = CT.ref('vat_in_20_146'), CT.ref('vat_in_10_150')
tax0 = env['account.tax'].create({'name': 'Achats exonérés', 'amount': 0, 'type_tax_use': 'purchase', 'company_id': company.id})
sa = env['res.partner'].create({'name': 'Fournisseur Alpha', 'is_company': True, 'ma_ice': '001234567000062', 'ma_if': '40112233'})
sb = env['res.partner'].create({'name': 'Fournisseur Bêta', 'is_company': True, 'ma_ice': '002345678000031', 'ma_if': '40998877'})
expense = env['account.account'].with_company(company).search([('company_ids', 'in', company.id), ('account_type', '=', 'expense')], limit=1)

def inv(partner, d, amount, tax, label):
    m = env['account.move'].with_company(company).create({
        'move_type': 'in_invoice', 'partner_id': partner.id, 'invoice_date': d, 'date': d,
        'invoice_line_ids': [Command.create({'name': label, 'quantity': 1, 'price_unit': amount, 'account_id': expense.id, 'tax_ids': [Command.set(tax.ids)]})],
    })
    m.action_post()
    return m

i1 = inv(sa, '2026-03-05', 1000, tax20, 'Matériel informatique')
i2 = inv(sb, '2026-03-12', 500, tax10, 'Hébergement')
i3 = inv(sa, '2026-03-20', 300, tax0, 'Prestation exonérée')
bank = env['account.journal'].search([('company_id', '=', company.id), ('type', '=', 'bank')], limit=1)
env['account.payment.register'].with_company(company).with_context(active_model='account.move', active_ids=i1.ids).create({'payment_date': '2026-03-15', 'journal_id': bank.id})._create_payments()

moves = i1 | i2 | i3
wiz = env['wizard.declaration.tva'].with_company(company).with_context(active_model='account.move', active_ids=moves.ids).create({
    'company_id': company.id, 'annee': 2026, 'regime': '1', 'periode_mensuelle': '3', 'prorata': 100.0})
wiz.action_generer_declaration()
print('LIGNES', [(l.num, l.mht, l.tx, l.tva, l.mp_id, str(l.dpai)) for l in wiz.line_ids])
act = wiz.action_confirmer_et_generer()
decl = env['declaration.tva.edi'].browse(act['res_id'])
content = decl.xml_file.content
with zipfile.ZipFile(io.BytesIO(content)) as zf:
    name = zf.namelist()[0]
    xml = zf.read(name)
open('/tmp/declaration_tva_exemple.xml', 'wb').write(xml)
print('DECLARATION', decl.name, decl.xml_filename, decl.nb_factures, decl.state)
env.cr.rollback()
print('ROLLBACK OK')
