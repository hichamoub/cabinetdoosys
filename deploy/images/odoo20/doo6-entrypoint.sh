#!/bin/bash
# Rend /tmp/odoo.conf depuis le gabarit et l'environnement, puis délègue à l'entrypoint officiel de l'image odoo.
set -e
python3 - <<'PY'
import os, re
tpl = open("/etc/odoo/odoo.conf.tpl", encoding="utf-8").read()
def sub(m):
    return os.environ.get(m.group(1)) or (m.group(2) or "")
out = re.sub(r"\$\{(\w+)(?::-([^}]*))?\}", sub, tpl)
open("/tmp/odoo.conf", "w", encoding="utf-8").write(out)
PY
export ODOO_RC=/tmp/odoo.conf
exec /entrypoint.sh "$@"
