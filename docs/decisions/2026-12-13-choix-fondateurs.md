# 2026-12-13 — Choix fondateurs de la plateforme doo6.ma

Contexte : demande du 13/12/2026 (H. Oubelkass) de créer une plateforme pour experts-comptables à partir des modules OCA/gratuits et des modules Doosys, avec portail client et base de gestion synchronisée. Vérification préalable : aucun projet existant (local, GitLab, GitHub).

| # | Décision | Alternative écartée | Motif |
|---|---|---|---|
| 1 | Une pile Docker par cabinet ; client = société (défaut), base dédiée ou pile d'extension (un ou plusieurs clients) ; synchronisation vers la base cabinet | base unique multi-société pour tout | isolation, performance, gestion centralisée conservée |
| 2 | Nextcloud par client (dossier de groupe), Nextcloud dédié en Docker si besoin | Nextcloud Doosys mutualisé | séparation des données clients |
| 3 | Hébergement sur serveur au choix, orchestration Cetmix Tower (nœud maître Odoo 19) ; fusion possible avec l'offre Cetmix | scripts shell seuls | robustesse, migration de serveur, catalogue |
| 4 | Odoo 20 CE pour les piles cabinet ; portages OCA 19→20 et packs Doosys 18→20 confirmés | Odoo 18 | cohérence avec odoodoosys, MCP, outils de portage |
| 5 | Bascule communautaire : suppression des dépendances Enterprise (`documents_spreadsheet` → `mis_builder` + `spreadsheet_oca`) | garder Enterprise | licence, coût, SaaS |
| 6 | Tout en v1, en 9 lots séquencés | MVP réduit | demande explicite |
| 7 | OCR Tesseract et/ou LLM au choix par cabinet et type de pièce ; multi-LLM (Anthropic, OpenAI, Google, Mistral, Ollama) choisi par le cabinet | Claude seul | indépendance, coût, souveraineté |
| 8 | Telegram seulement en v1 ; WhatsApp plus tard | WhatsApp dès v1 | simplicité, pas de compte Meta Business |
| 9 | Plateforme IA propre au cabinet, séparée de l'Hermes Doosys (`~/.hermes`) | réutiliser Hermes | isolation des clés et bots, produit vendable |
| 10 | Sous-agents = employés Odoo « Agent IA » avec compétences (`doosys_hr_agents`) | modèle d'agents ad hoc | motif déjà en production chez Doosys, lisible par le cabinet |
| 11 | Sous-domaines `<cabinet>.doo6.ma` et `<client>.doo6.ma` | `cabinet.cloudoosys.com` | marque produit |
| 12 | Dépôt dédié `hichamoub/cabinetdoosys`, clé de déploiement, push systématique | dans odoodoosys | produit distinct, cycle de vie propre |
