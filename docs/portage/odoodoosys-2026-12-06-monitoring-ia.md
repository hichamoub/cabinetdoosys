# Modules Odoo Apps : server_monitor, agentui_online, ki_claude_integration, odoo_turbo_ai_agent (2026-12-06)

Quatre modules gratuits d'Odoo Apps, installés et testés sur la base `demo` (Odoo 20 CE, conteneur `odoo20`).
Aucun n'est installé sur DOOSYS : voir « Mise en production » en bas.

| Module | Version source | Licence | Portage 20.0 | État demo |
|---|---|---|---|---|
| `server_monitor` (Hoang Minh Hieu) | 18.0.1.0.1 | LGPL-3 | oui, `20.0.1.0.1` | 4 pages OK (Serveur, PostgreSQL, Odoo, Journal) |
| `agentui_online` (AgentUI) | 20.0.2.0.2 | LGPL-3 | JS Owl 3 corrigé (la « 20.0 » de l'éditeur plantait : `useState is not a function`) | hub affiché ; connexion = compte SaaS agentui.ai à ouvrir par un admin |
| `ki_claude_integration` (Kalvyai) | 20.0.1.1.1 | LGPL-3 | aucun | serveur MCP opérationnel : 16 outils, OAuth 2.1, clés API Odoo |
| `odoo_turbo_ai_agent` (Techspawn) | 19.0.1.1.0 (la fiche 16.0 demandée a une 19.0) | GPL-3 | oui, `20.0.1.1.0` | installé, 6 tests unitaires OK |

## server_monitor — portage 18.0 → 20.0

- `res.groups.category_id` → `res.groups.privilege` (`privilege_id`), groupe « Server Monitor / Viewer » impliqué par `base.group_system`.
- `@http.route(type="json")` → `type="jsonrpc"` (alias déprécié depuis 19.0).
- `ir.config_parameter.get_param` supprimé → `get_str(key, None)`.
- `read_group(domain, ["file_size:sum"], [])` → `_read_group(domain, [], ["file_size:sum"])` (tuples).
- `bus.presence` → `mail.presence` ; `registry._Registry__caches` → `registry.registry_caches__` (valeurs `(séquence, cache)`).
- `payment.provider.state` n'existe plus → `is_published`.
- Owl 3 : `useState`→`proxy`, `useRef`→`signal.ref()` + `t-ref="this.xRef"`, préfixe `this.` dans les templates, `t-esc`→`t-out`, correction du libellé « Core NaN » (`core_index`).
- Page « Journal » : « Log file not available » tant qu'Odoo écrit sur stdout (Docker) ; renseigner le paramètre système
  `server_monitor.logfile` si un fichier journal est monté. Les métriques serveur sont celles du conteneur.
- Script réutilisable : `scripts/odoo20_owl3_port.py <module>/static/src` (JS + templates), à relire ensuite à la main.

## odoo_turbo_ai_agent — portage 19.0 → 20.0

- `security/ir.model.access.csv` → `security/ir.access.csv` ; `discuss.channel.member.fetched_message_id` supprimé des données.
- `_notify_thread(message, msg_vals=…)` → `_notify_thread(message, **kwargs)` ; `get_param` → `get_str`.
- **Réserve forte** : le module envoie à un service tiers (`turboaiagent.techspawn.net`) la clé OpenAI **et** les identifiants
  PostgreSQL (hôte, port, utilisateur, mot de passe, base) **et** un login/mot de passe Odoo, en clair dans le JSON.
  Ne pas le configurer sur DOOSYS avec des identifiants réels ; au mieux une base de test et un utilisateur Odoo en lecture seule.
  Le port 5432 n'est de toute façon pas exposé hors du réseau Docker. Le connecteur Claude (ki_claude) rend le même service
  sans sortir d'identifiants.

## ki_claude_integration — tests demo

- `/claude/health` 200 (`mcp_url` = https://manager.cloudoosys.com:9443/claude/mcp), `/claude/api`, `/claude/tools` (16),
  `/claude/models` (50), `/claude/models/res.partner/fields`.
- MCP Streamable HTTP : `initialize`, `tools/list`, `tools/call odoo_count` (115 partenaires), `odoo_search hr.employee` → OK
  avec une clé API Odoo (`res.users.apikeys`, durée max 90 jours) en Bearer ; routes `auth="none"` → il faut une session
  liée à la base (cookie) ou un `dbfilter`, sinon 404 avec plusieurs bases.
- Écriture/suppression désactivées par défaut (réglages admin dans Claude Connector → Overview).
- Utilisation : claude.ai → Settings → Connectors → Add custom connector → URL ci-dessus (OAuth) ; Claude Code → clé API.

## agentui_online

- Pont vers le SaaS agentui.ai (création d'applications Odoo par prompt, modèles `x_agentui_*`). Nécessite qu'un admin clique
  « Connect to AgentUI » et crée un compte chez l'éditeur ; non testé au-delà de l'affichage (dépend d'un compte externe).

## Mise en production (DOOSYS)

Commandes à lancer par l'utilisateur (écriture prod refusée aux agents), après sauvegarde :

    docker exec odoo20-db pg_dump -U odoo -Fc DOOSYS > ~/backups/odoo/DOOSYS-avant-modules-$(date +%Y%m%d-%H%M).dump
    docker exec odoo20 odoo -c /etc/odoo/odoo.conf -d DOOSYS -i server_monitor,ki_claude_integration --stop-after-init --no-http

`odoo_turbo_ai_agent` et `agentui_online` : à décider (dépendances SaaS externes, voir réserves).
