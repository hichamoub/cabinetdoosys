"""Client « distant » local : exécute les appels RPC dans la même base, sur une autre société (l'Odoo du client).
Les résultats passent par JSON pour reproduire ce que renvoie un vrai Odoo (listes [id, nom], dates en chaînes)."""
import json
from datetime import datetime

from odoo import fields


class LocalClient:
    def __init__(self, env, company, version='20.0'):
        self.env = env
        self.company = company
        self._version = version
        self._fields_cache = {}

    def version(self):
        return self._version

    @property
    def major(self):
        return int(self._version.split('.')[0])

    @property
    def uid(self):
        return self.env.uid

    def _model(self, name, context=None):
        return self.env[name].sudo().with_company(self.company).with_context(**(context or {}))

    def execute(self, model, method, *args, **kwargs):
        context = kwargs.pop('context', None)
        Model = self._model(model, context)
        if method in ('write', 'read', 'action_post', 'unlink') and args and isinstance(args[0], list):
            result = getattr(Model.browse(args[0]), method)(*args[1:], **kwargs)
        else:
            result = getattr(Model, method)(*args, **kwargs)
        if method == 'create':
            return result.id if len(result) == 1 else result.ids
        if method in ('write', 'action_post', 'unlink'):
            return True
        return json.loads(json.dumps(result, default=lambda o: o.strftime('%Y-%m-%d %H:%M:%S') if isinstance(o, datetime) else str(o)))

    def search_read(self, model, domain, fields_list, **kwargs):
        return self.execute(model, 'search_read', domain, fields=fields_list, **kwargs)

    def fields(self, model):
        if model not in self._fields_cache:
            self._fields_cache[model] = set(self.env[model].fields_get(attributes=['type']).keys())
        return self._fields_cache[model]


def today():
    return fields.Date.today()
