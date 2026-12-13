# Image doo6/odoo20 : odoo:20 officielle + dépendances Python des modules OCA/Doosys + modules de la plateforme.
# Contexte de build = racine du dépôt (COPY oca/ et addons/). En développement, les volumes montent ces dossiers.
# Construire : docker compose -f deploy/compose/cabinet.yml build odoo   (ou deploy/scripts/stack.sh <pile> build odoo)
FROM odoo:20
USER root
# typing_extensions est fourni par Debian (pas de RECORD) : on l'épingle pour que pip ne tente pas de le remplacer.
RUN TE=$(python3 -c "import importlib.metadata as m; print(m.version('typing_extensions'))") \
    && pip install --no-cache-dir --break-system-packages \
        "typing_extensions==$TE" \
        "packaging" \
        "fsspec>=2025.3.0" \
        "webdav4[fsspec]>=0.10" \
        "python-slugify>=8" \
        "openpyxl>=3.1" \
        "xlrd>=2.0" \
        "openupgradelib" \
    && rm -rf /root/.cache
COPY deploy/images/odoo20/odoo.conf.tpl /etc/odoo/odoo.conf.tpl
COPY deploy/images/odoo20/doo6-entrypoint.sh /doo6-entrypoint.sh
RUN chmod +x /doo6-entrypoint.sh && mkdir -p /mnt/oca /mnt/addons && chown -R odoo:odoo /mnt/oca /mnt/addons
COPY --chown=odoo:odoo oca/ /mnt/oca/
COPY --chown=odoo:odoo addons/ /mnt/addons/
USER odoo
ENV ODOO_RC=/tmp/odoo.conf
ENTRYPOINT ["/doo6-entrypoint.sh"]
CMD ["odoo"]
