; Gabarit rendu au démarrage par /doo6-entrypoint.sh : ${VAR} ou ${VAR:-défaut} remplacés par l'environnement.
[options]
addons_path = /mnt/oca,/mnt/addons
data_dir = /var/lib/odoo
admin_passwd = ${ODOO_ADMIN_PASSWD}
db_host = ${HOST:-db}
db_port = ${PORT:-5432}
db_user = ${USER:-odoo}
db_password = ${PASSWORD}
dbfilter = ${ODOO_DBFILTER:-.*}
list_db = ${ODOO_LIST_DB:-True}
http_interface = 0.0.0.0
http_port = 8069
gevent_port = 8072
proxy_mode = True
workers = ${ODOO_WORKERS:-2}
max_cron_threads = ${ODOO_CRON_THREADS:-1}
limit_memory_soft = ${ODOO_LIMIT_MEMORY_SOFT:-671088640}
limit_memory_hard = ${ODOO_LIMIT_MEMORY_HARD:-805306368}
limit_time_cpu = ${ODOO_LIMIT_TIME_CPU:-600}
limit_time_real = ${ODOO_LIMIT_TIME_REAL:-1200}
log_level = ${ODOO_LOG_LEVEL:-info}
unaccent = True
server_wide_modules = ${ODOO_SERVER_WIDE_MODULES:-base,web,queue_job}

[queue_job]
; exécuteur de tâches asynchrones (extraction des pièces, archivage, connecteur)
channels = ${ODOO_QUEUE_CHANNELS:-root:2,root.cabinet:1}
scheme = http
host = 127.0.0.1
port = 8069
jobrunner_db_host = ${HOST:-db}
jobrunner_db_port = ${PORT:-5432}
jobrunner_db_user = ${USER:-odoo}
jobrunner_db_password = ${PASSWORD}
