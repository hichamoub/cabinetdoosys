from . import models
from . import wizard


def post_init_hook(env):
    for dossier in env['cabinet.dossier'].search([('alias_name', '=', False)]):
        dossier.alias_name = f"pieces-{dossier.code.lower()}"
