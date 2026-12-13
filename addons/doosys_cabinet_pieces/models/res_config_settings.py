from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    doo6_ocr_url = fields.Char("URL du service d'extraction", config_parameter='doo6.ocr_url', default='http://ocr:8020')
    doo6_pieces_engine = fields.Selection([('', "Selon le type de pièce"), ('tesseract', "Tesseract (sans LLM)"), ('llm', "LLM"),
                                           ('tesseract+llm', "Tesseract puis LLM"), ('none', "Aucune extraction")],
                                          string="Moteur imposé", config_parameter='doo6.pieces.engine')
    doo6_pieces_extract_on_receive = fields.Boolean("Extraire dès la réception", config_parameter='doo6.pieces.extract_on_receive', default=True)
    doo6_pieces_archive_on_receive = fields.Boolean("Archiver dans Nextcloud dès la réception", config_parameter='doo6.pieces.archive_on_receive', default=True)
    doo6_pieces_storage_code = fields.Char("Code du stockage Nextcloud (fs.storage)", config_parameter='doo6.pieces.storage_code',
                                           help="Stockage WebDAV (fs.storage) pointant sur le Nextcloud du cabinet. Vide = pas d'archivage.")
