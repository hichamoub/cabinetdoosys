from . import models

# register the "fs_folder" field type (fields.Field._by_type__) at module load so
# that manual ir.model.fields of ttype fs_folder can be loaded without the tests
from . import fields  # noqa: F401
from . import controllers
