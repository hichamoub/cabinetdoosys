import base64
from datetime import date

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
OCR_RESULT = {
    "filename": "f.png", "pages": 1, "engine": "tesseract", "ocr_confidence": 0.93, "text": "MAROC TELECOM SA ...",
    "fields": {"partner_ice": "001561191000066", "partner_if": "3301123", "date": "2026-11-15", "numero": "FT-2026-04512",
               "montant_ht": 1500.0, "montant_ttc": 1800.0, "taux_tva": 20, "partner_name_devine": "MAROC TELECOM SA"},
}


@tagged('post_install', '-at_install')
class TestPieces(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_str('doo6.pieces.extract_on_receive', 'False')
        cls.env['ir.config_parameter'].sudo().set_str('doo6.pieces.archive_on_receive', 'False')
        cls.partner = cls.env['res.partner'].create({'name': "Client Pièces SARL", 'is_company': True})
        cls.dossier = cls.env['cabinet.dossier'].create({
            'name': "Client Pièces", 'partner_id': cls.partner.id, 'regime': 'is', 'tva_periodicity': 'monthly',
            'date_start': date(2026, 1, 1),
        })
        cls.dossier.with_context(cabinet_skip_chart=True).action_create_company()
        cls.company = cls.dossier.company_id
        cls.env['account.chart.template'].try_loading('ma', cls.company, install_demo=False)
        cls.ptype = cls.env.ref('doosys_cabinet_pieces.ptype_achat')

    def _piece(self, **vals):
        piece = self.env['cabinet.piece'].create({'dossier_id': self.dossier.id, 'type_id': self.ptype.id, 'source': 'portal',
                                                  'file': base64.b64encode(PNG_1PX).decode(), 'file_name': 'f.png', **vals})
        return piece

    def test_alias_and_sequence(self):
        self.assertEqual(self.dossier.alias_name, f"pieces-{self.dossier.code.lower()}")
        self.assertEqual(self.dossier.alias_id.alias_model_id.model, 'cabinet.piece')
        piece = self._piece()
        self.assertTrue(piece.name.startswith('P'))
        self.assertTrue(piece.attachment_id)
        self.assertTrue(piece.checksum)
        self.assertEqual(piece.state, 'received')

    def test_duplicate(self):
        p1 = self._piece()
        p2 = self._piece()
        self.assertEqual(p2.state, 'duplicate')
        self.assertEqual(p2.duplicate_of_id, p1)

    def test_extraction_proposal_validation_memory(self):
        piece = self._piece()
        piece._apply_extraction(OCR_RESULT, 'tesseract')
        self.assertEqual(piece.state, 'extracted')
        self.assertEqual((piece.ext_ice, piece.ext_number, piece.ext_date), ('001561191000066', 'FT-2026-04512', date(2026, 11, 15)))
        self.assertEqual(piece.ext_amount_total, 1800.0)
        self.assertEqual(piece.period_date, date(2026, 11, 1))
        self.assertFalse(piece.partner_id)
        piece.action_propose()
        self.assertEqual(piece.state, 'to_validate')
        self.assertTrue(piece.partner_id)
        self.assertEqual(piece.partner_id.ma_ice, '001561191000066')
        move = piece.move_id
        self.assertEqual((move.move_type, move.state, move.company_id), ('in_invoice', 'draft', self.company))
        self.assertEqual(move.amount_total, 1800.0)
        self.assertEqual(move.invoice_line_ids.tax_ids.amount, 20.0)
        # pièce jointe copiée sur la facture
        self.assertTrue(self.env['ir.attachment'].search([('res_model', '=', 'account.move'), ('res_id', '=', move.id)]))
        piece.action_validate()
        self.assertEqual((piece.state, move.state), ('posted', 'posted'))
        memory = self.env['cabinet.piece.memory'].search([('partner_id', '=', piece.partner_id.id), ('company_id', '=', self.company.id)])
        self.assertEqual(len(memory), 1)
        self.assertEqual(memory.account_id, move.invoice_line_ids.account_id)
        # 2e pièce du même fournisseur : tiers reconnu par ICE, imputation reprise
        p2 = self._piece(ext_partner_name='MAROC TELECOM', ext_ice='001561191000066', ext_amount_untaxed=900, ext_amount_total=1080,
                         ext_tax_rate=20, state='extracted', confidence=0.9)
        p2._match_partner()
        self.assertEqual((p2.partner_id, p2.partner_match), (piece.partner_id, 'ice'))
        p2.action_propose()
        self.assertEqual(p2.move_id.invoice_line_ids.account_id, memory.account_id)
        self.assertIn("mémoire", p2.proposal_note)

    def test_invalid_ice_not_blocking(self):
        piece = self._piece(ext_partner_name='Fournisseur Inconnu', ext_ice='001523236000019', ext_amount_total=100, state='extracted')
        piece.action_propose()
        self.assertTrue(piece.partner_id)
        self.assertFalse(piece.partner_id.ma_ice)
        self.assertIn("invalide", piece.proposal_note)

    def test_missing_pieces(self):
        missing = self.env['cabinet.piece']._missing_pieces(self.dossier, months_back=2)
        self.assertEqual({m['type'].code for m in missing}, {'banque'})
        self.assertEqual(len(missing), 2)
        month = missing[0]['month']
        self._piece(type_id=self.env.ref('doosys_cabinet_pieces.ptype_banque').id, period_date=month)
        self.assertEqual(len(self.env['cabinet.piece']._missing_pieces(self.dossier, months_back=2)), 1)

    def test_reject(self):
        piece = self._piece(ext_partner_name='X', ext_amount_total=50, state='extracted')
        piece.action_propose()
        piece.action_reject()
        self.assertEqual((piece.state, piece.move_id.state), ('rejected', 'cancel'))
