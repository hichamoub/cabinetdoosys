# Copyright 2018 ACSONE (http://www.acsone.eu).
# @author: Laurent Mignon <laurent.mignon@acsone.eu>
# Copyright 2018 Camptocamp SA (http://www.camptocamp.com).
# @author: Simone Orsi <simone.orsi@camptocamp.com>
# Copyright 2020 Akretion (http://www.akretion.com).
# @author: Sébastien BEAU <sebastien.beau@akretion.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).
"""Odoo 20 port of ``odoo_test_helper.FakeModelLoader``.

odoo-test-helper 2.1.3 (latest release) still relies on
``MetaModel.module_to_models`` / ``Registry.setup_models`` which no longer exist
in Odoo >= 19. This is a trimmed copy adapted to the Odoo 20 registry:

* model definitions are registered through ``MetaModel._module_to_models__``,
* ``Registry.load()`` refuses to run on a ready registry, so the model classes
  are added with ``model_classes.add_to_registry()`` directly,
* the setup is done with ``Registry._setup_models__()``,
* restoring the registry re-installs ``_base_classes__`` / ``_inherit_children``
  of the original models and forces a full re-setup.
"""
import logging
from unittest import mock

from odoo import models
from odoo.orm import model_classes
from odoo.tools import OrderedSet

try:
    from odoo.tests.common import SETATTR_SOURCES

    SETATTR_SOURCES.update(
        {
            "update_registry": ("/fs_folder/tests/fake_model_loader.py",),
            "restore_registry": ("/fs_folder/tests/fake_model_loader.py",),
        }
    )
except ImportError:  # pragma: no cover
    pass

module_to_models = models.MetaModel._module_to_models__
_logger = logging.getLogger(__name__)


class FakeModelLoader:
    """Loader for Odoo tests fake models (see odoo_test_helper for the usage)."""

    _original_registry = None
    _original_module_to_models = None
    _module_name = None

    def __init__(self, env, __module__):
        self.env = env
        self._module_name = __module__.split(".")[2]

    def _backup_model(self, model):
        return {
            "base": model._base_classes__,
            "_fields": dict(model._fields),
            "_inherit_children": OrderedSet(model._inherit_children),
            "_inherits_children": set(model._inherits_children),
        }

    def backup_registry(self):
        self._original_registry = {}
        self._original_module_to_models = {}
        for model_name, model in self.env.registry.models.items():
            self._original_registry[model_name] = self._backup_model(model)
        for key in module_to_models:
            self._original_module_to_models[key] = list(module_to_models[key])

    def _clean_module_to_model(self):
        for key in self._original_module_to_models:
            module_to_models[key] = list(self._original_module_to_models[key])
        for key in set(module_to_models.keys()).difference(
            self._original_module_to_models.keys()
        ):
            # remove module that have been added during the test
            del module_to_models[key]

    def update_registry(self, odoo_models):
        # Fields are computed at the end: flush before reloading the registry
        self.env.flush_all()
        self._clean_module_to_model()
        for model in odoo_models:
            if model not in module_to_models[self._module_name]:
                module_to_models[self._module_name].append(model)

        registry = self.env.registry
        with mock.patch.object(self.env.cr, "commit"):
            # Registry.load() asserts ``not self.ready``: replicate its body
            for _seq, cache in registry.registry_caches__.values():
                cache.clear()
            model_names = []
            for model_def in odoo_models:
                model_cls = model_classes.add_to_registry(registry, model_def)
                model_names.append(model_cls._name)
            registry._setup_models__(self.env.cr)
            registry.init_models(
                self.env.cr, model_names, {"module": self._module_name}
            )

    def restore_registry(self):
        registry = self.env.registry
        # Restore the inheritance structure of the original models so that a
        # full re-setup rebuilds their fields without the fake extensions.
        for name, ori in self._original_registry.items():
            if name not in registry.models:
                continue
            model = registry[name]
            model._base_classes__ = ori["base"]
            model._inherit_children = ori["_inherit_children"]
            model._inherits_children = ori["_inherits_children"]
        # Drop the fake models created during the test. ``del registry[name]``
        # also discards the name from every model's ``_inherit_children``.
        for name in list(registry.models):
            if name not in self._original_registry:
                del registry[name]
        self._clean_module_to_model()
        # Force a full re-setup so ``__bases__`` and ``_fields__`` are rebuilt
        # from the restored ``_base_classes__``.
        for model in registry.models.values():
            model._setup_done__ = False
        with mock.patch.object(self.env.cr, "commit"):
            registry._setup_models__(self.env.cr)
