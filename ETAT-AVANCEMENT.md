# État d'avancement — plateforme experts-comptables doo6.ma

Dernière mise à jour : 2026-12-13 (session Claude Code). Lire d'abord `docs/CONCEPTION.md`, puis ce fichier.

## Fait
- 13/12 : vérification de l'existant (aucun projet cabinet comptable ; packs fiscaux Doosys trouvés sur GitLab : `doosys1/balance_doosys`, `doosys1/ras`, `doosys_commun/teledeclaration`).
- 13/12 : conception validée (`docs/CONCEPTION.md`), décisions consignées (`docs/decisions/2026-12-13-choix-fondateurs.md`).
- 13/12 : dépôt créé, arborescence, clé de déploiement `~/.ssh/cabinetdoosys_deploy` (alias SSH `github-cabinetdoosys`).

## En cours
- Lot 0 — Socle : rien de commencé.

## Reste à faire (ordre)
Lot 0 Socle → 1 Communautaire → 2 Cœur → 3 Pièces + OCR → 4 Portail → 5 Fiscal MA → 6 Gestion + connecteur → 7 Plateforme IA → 8 Maître Tower + paie. Détail et livrables : `docs/CONCEPTION.md` § 9.

## Points en attente de l'utilisateur
- Ajouter la clé publique `~/.ssh/cabinetdoosys_deploy.pub` en *deploy key* (écriture) sur `hichamoub/cabinetdoosys`, puis premier push.
- Accès DNS `doo6.ma` (wildcard, Let's Encrypt).
- Confirmer avec l'auteur de `balance_doosys` la bascule `documents_spreadsheet` → `mis_builder`.

## Commandes utiles
```bash
cd ~/cabinetdoosys && git status
ssh -T git@github-cabinetdoosys          # test de la clé (réponse « successfully authenticated »)
git push -u origin main                  # premier push
```
