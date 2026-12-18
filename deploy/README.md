# Déploiement doo6 — piles Docker

Une **pile** = un dossier `deploy/stacks/<nom>/` contenant un `.env` (secrets, ports, profils ; jamais versionné) et un
fichier compose commun selon le type (`deploy/compose/*.yml`). Toutes les piles d'un serveur partagent le réseau Docker
externe `doo6-net` (créé par `new-stack.sh`) : Traefik y route les sous-domaines, les piles d'extension y joignent leur cabinet.

| Type | Compose | Services | Usage |
|---|---|---|---|
| `cabinet` | `cabinet.yml` | db, odoo (+ profil `nextcloud` : nextcloud, redis) (+ profil `ai` : ocr, mcp, agent, gateway) | une par cabinet ; base cabinet + bases clients dédiées |
| `extension` | `extension.yml` | db, odoo | un Odoo pour un ou plusieurs clients lourds, synchronisé avec la pile cabinet |
| `nextcloud` | `nextcloud-client.yml` | db, redis, nextcloud | Nextcloud dédié à un client |
| `traefik` | `traefik.yml` | traefik | une par serveur de production (80/443, Let's Encrypt) |

## Commandes

```bash
deploy/scripts/new-stack.sh cabinet acme --domain acme.doo6.ma --profiles nextcloud,ai   # crée deploy/stacks/acme/.env
deploy/scripts/stack.sh acme build                 # images doo6/odoo20, doo6/ocr, doo6/ai (ou docker build, voir ci-dessous)
deploy/scripts/stack.sh acme up -d                 # démarre les services des profils actifs
deploy/scripts/init-db.sh acme acme "Cabinet ACME" # base « acme » : base, web, l10n_ma, fr_FR, société nommée
deploy/scripts/stack.sh acme ps | logs -f odoo | down
deploy/scripts/new-stack.sh extension 1 --cabinet doo6-acme --domain k.doo6.ma   # pile d'extension doo6-acme-ext-1
deploy/scripts/new-stack.sh nextcloud k --cabinet doo6-acme --domain k.doo6.ma   # Nextcloud dédié au client k
```

Options `new-stack.sh` : `--dev` (Odoo threadé, mémoire réduite, dbfilter `.*`, sources montées), `--port-base 8100`
(ports locaux dérivés : 8169 Odoo, 8172 websocket, 8180 Nextcloud, 8120 ocr, 8121 mcp, 8122 agent, 8123 gateway).

## Images

| Image | Dockerfile | Construction |
|---|---|---|
| `doo6/odoo20` | `deploy/images/odoo20/Dockerfile` | `docker build -f deploy/images/odoo20/Dockerfile -t doo6/odoo20:dev .` (contexte = racine ; copie `oca/` et `addons/`) |
| `doo6/ocr` | `deploy/images/ocr/Dockerfile` | Tesseract fra/ara/eng, OpenCV, pdf2image, FastAPI, litellm |
| `doo6/ai` | `deploy/images/ai/Dockerfile` | mcp, agent, gateway (même image, trois commandes) |

L'image Odoo rend sa configuration au démarrage depuis `odoo.conf.tpl` et l'environnement (`ODOO_WORKERS`, `ODOO_DBFILTER`,
`ODOO_ADMIN_PASSWD`, limites mémoire…). En développement, `addons/` et `oca/` sont montés ; en production ils sont dans l'image
(`ADDONS_SRC`/`OCA_SRC` vides, `ADDONS_RO=:ro`).

## Production
- Traefik : `TRAEFIK_ENABLE=true` et `TRAEFIK_RULE=Host(\`a.doo6.ma\`) || Host(\`k.doo6.ma\`)` dans le `.env` de la pile ;
  `ODOO_DBFILTER=^%d$` (base = premier libellé du sous-domaine) ; `BIND_IP=127.0.0.1` reste (Traefik passe par `doo6-net`).
- Secrets : uniquement dans `deploy/stacks/<nom>/.env` (mode 600). Clés LLM et jeton Telegram : ceux du cabinet.
- Sauvegardes et déplacement de pile : plans de vol Cetmix Tower (lot 8). En attendant : `docker compose ... exec db pg_dumpall`
  + volumes `odoo-data`, `nc-data`.
- Hôte actuel (depuis le 2026-12-18) : doo6, 158.69.27.163, `/root/cabinetdoosys`. Pas de Traefik : le Nginx Proxy Manager de l'hôte
  (conteneur `nginx`, branché sur `doo6-net`) publie `https://demo.doo6.ma` → `doo6-demo-odoo:8069` et `https://nc.demo.doo6.ma`
  → `doo6-demo-nextcloud:80` (confs custom `proxy_host/doo6-demo.doo6.ma.conf` et `doo6-nc.demo.doo6.ma.conf`, gestionnaire de bases bloqué).
- Sauvegarde : `deploy/scripts/backup-stack.sh <pile> [dossier] [jours]` (dump -Fc par base, rôles, volumes, SHA256SUMS ; rétention 7 j).
- Cetmix Tower (cetmix18) : Jet Template `doo6_cabinet_stack` « doo6 - Pile cabinet » (Démarrer / Arrêter / Redémarrer / Sauvegarder /
  État), Jet `doo6_demo` (variable `doo6_stack=demo`), sauvegarde quotidienne 03:30 UTC dans `/root/backups/doo6/`.

## Santé
- Odoo : `GET /web/database/selector` (200). Nextcloud : `GET /status.php`. ocr : `GET :8020/health`. mcp : `GET :8021/health`.
  agent : `GET :8022/health`. gateway : `GET :8023/health`.

## Dépannage
- Nextcloud « Installing of nextcloud failed! » (base absente au premier démarrage) : `docker exec -u www-data <pile>-nextcloud php occ
  maintenance:install --database pgsql --database-host db --database-name nextcloud --database-user <DB_USER> --database-pass <DB_PASSWORD>
  --admin-user admin --admin-pass <NEXTCLOUD_ADMIN_PASSWORD>`, puis `occ config:system:set trusted_domains N --value=<domaine>` et
  `memcache.locking` / `redis host` si besoin. Le service `nc-dbinit` évite ce cas sur une pile neuve.
- Utilisateur IA : `deploy/scripts/ai-user.sh <pile> <base>` (clé API scope rpc, 10 ans, groupe « doo6 Assistant IA »).
