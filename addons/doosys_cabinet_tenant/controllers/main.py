import hmac
import json
import logging

from odoo import http, release
from odoo.http import request
from odoo.modules.module import get_manifest

_logger = logging.getLogger(__name__)
DOO6_MODULES = ('doosys_cabinet', 'doosys_cabinet_pieces', 'doosys_cabinet_portal', 'doosys_cabinet_gestion',
                'doosys_cabinet_connector', 'doosys_cabinet_fiscal_ma', 'doosys_cabinet_ai', 'doosys_cabinet_tenant')


class Doo6Tenant(http.Controller):

    def _check_token(self):
        expected = request.env['ir.config_parameter'].sudo().get_str('doo6.tenant_token')
        given = request.httprequest.headers.get('X-Doo6-Token') or request.params.get('token') or ''
        if not expected or not hmac.compare_digest(expected, given):
            return request.make_json_response({'error': 'unauthorized'}, status=401)
        return None

    @http.route('/doo6/health', type='http', auth='none', methods=['GET'], csrf=False, save_session=False)
    def health(self, **kw):
        """Sonde sans secret : la base répond et les modules doo6 sont là."""
        env = request.env(su=True)
        env.cr.execute("SELECT 1")
        installed = env['ir.module.module'].search_read([('name', 'in', DOO6_MODULES), ('state', '=', 'installed')], ['name', 'latest_version'])
        return request.make_json_response({
            'status': 'ok', 'db': env.cr.dbname, 'odoo': release.version,
            'modules': {m['name']: m['latest_version'] for m in installed},
        })

    @http.route('/doo6/inventory', type='http', auth='none', methods=['GET'], csrf=False, save_session=False)
    def inventory(self, **kw):
        """Inventaire pour le maître : sociétés, dossiers par mode, utilisateurs, taille de la base. Jeton requis."""
        refused = self._check_token()
        if refused:
            return refused
        env = request.env(su=True)
        cr = env.cr
        cr.execute("SELECT pg_database_size(current_database())")
        db_size = cr.fetchone()[0]
        cr.execute("SELECT COALESCE(SUM(file_size), 0) FROM ir_attachment")
        att_size = cr.fetchone()[0]
        dossiers = env['cabinet.dossier']._read_group([], ['mode'], ['__count'])
        data = {
            'db': cr.dbname,
            'cabinet_slug': env['ir.config_parameter'].get_str('doo6.cabinet_slug'),
            'db_size_bytes': db_size,
            'attachments_bytes': att_size,
            'companies': env['res.company'].search_read([], ['name', 'cabinet_dossier_id', 'is_cabinet_office']),
            'dossiers_by_mode': {mode: count for mode, count in dossiers},
            'users_internal': env['res.users'].search_count([('share', '=', False), ('active', '=', True)]),
            'users_portal': env['res.users'].search_count([('share', '=', True), ('active', '=', True)]),
            'modules': {m['name']: m['latest_version'] for m in env['ir.module.module'].search_read(
                [('name', 'in', DOO6_MODULES), ('state', '=', 'installed')], ['name', 'latest_version'])},
        }
        return request.make_json_response(data)
