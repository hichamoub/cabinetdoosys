# Sources des modules tiers (oca/)

Généré par `scripts/oca_sources.py` depuis `oca/ORIGINS.json`. Chaque module garde sa licence d'origine.

| Module | Version | Licence | Origine | Portage | Dépendances |
|---|---|---|---|---|---|
| `account_asset_management` | 20.0.1.0.5 | AGPL-3 | OCA/account-financial-tools 19.0 | 19.0→20.0 (2026-12-13) | account, report_xlsx_helper |
| `account_chart_update` | 20.0.1.2.2 | AGPL-3 | OCA/account-financial-tools 19.0 | 19.0→20.0 (groupes de comptes retirés : account.group supprimé) (2026-12-13) | account |
| `account_credit_control` | 20.0.1.0.0 | AGPL-3 | OCA/credit-control 20.0 | copie (2026-12-13) | base, account, mail |
| `account_cutoff_base` | 20.0.1.0.1 | AGPL-3 | OCA/account-closing 18.0 | 18.0→20.0 (deprecated→active, Constraint) (2026-12-13) | account |
| `account_cutoff_start_end_dates` | 20.0.1.1.0 | AGPL-3 | OCA/account-closing 18.0 | 18.0→20.0 (2026-12-13) | account_cutoff_base, account_invoice_start_end_dates |
| `account_financial_report` | 20.0.0.0.27 | AGPL-3 | OCA/account-financial-reporting 19.0 | 19.0→20.0 (account.group → account.account.parent_id, t-call QWeb, Owl 3) (2026-12-13) | account, date_range, report_xlsx |
| `account_financial_risk` | 20.0.1.0.0 | AGPL-3 | OCA/credit-control 20.0 | copie (2026-12-13) | contacts, account |
| `account_fiscal_year` | 20.0.1.0.1 | AGPL-3 | OCA/account-financial-tools 19.0 | 19.0→20.0 (2026-12-13) | account |
| `account_fiscal_year_closing` | 20.0.1.0.1 | AGPL-3 | OCA/account-closing 18.0 | 18.0→20.0 (_read_group) (2026-12-13) | account |
| `account_invoice_refund_link` | 20.0.1.0.0 | AGPL-3 | OCA/account-invoicing 20.0 | copie (2026-12-13) | account |
| `account_invoice_start_end_dates` | 20.0.1.0.0 | LGPL-3 | OCA/account-closing 20.0 | copie (2026-12-13) | account |
| `account_journal_restrict_mode` | 20.0.1.0.0 | AGPL-3 | OCA/account-financial-tools 20.0 | copie (2026-12-13) | account |
| `account_lock_date_update` | 20.0.1.0.0 | AGPL-3 | OCA/account-financial-tools 20.0 | copie (2026-12-13) | account |
| `account_mass_reconcile` | 20.0.1.0.0 | AGPL-3 | OCA/account-reconcile 18.0 (pas de 19.0) | 18.0→20.0 (Registry, _search().where_clause, icônes Material, ir.rule → ir.access.csv) (2026-12-13) | account |
| `account_move_line_tax_editable` | 20.0.1.0.1 | AGPL-3 | OCA/account-financial-tools 20.0 | copie (2026-12-13) | account |
| `account_move_name_sequence` | 20.0.1.0.5 | AGPL-3 | OCA/account-financial-tools 19.0 | 19.0→20.0 (document_sequence_editable, ir.access désactivé) (2026-12-13) | account |
| `account_reconcile_model_oca` | 20.0.1.3.1 | LGPL-3 | OCA/account-reconcile 18.0 (pas de 19.0) | 18.0→20.0 (vocabulaire account.reconcile.model 20, _retrieve_partner multi-enregistrements, execute_query, ir.access.csv) (2026-12-13) | account |
| `account_reconcile_oca` | 20.0.1.2.3 | AGPL-3 | OCA/account-reconcile 19.0 | 19.0→20.0 (review_state au lieu de checked, Query/SQL/_table_sql, Owl 3 : widget de lettrage, kanban, formulaire, notebook) (2026-12-13) | account_statement_base |
| `account_statement_base` | 20.0.1.0.0 | LGPL-3 | OCA/account-reconcile 20.0 | copie (2026-12-13) | account |
| `account_statement_import_base` | 20.0.1.0.0 | LGPL-3 | OCA/bank-statement-import 20.0 | copie (2026-12-13) | account_statement_base |
| `account_statement_import_file` | 20.0.1.0.1 | LGPL-3 | OCA/bank-statement-import 19.0 | 19.0→20.0 (res.partner.bank account_number/bank_name, Binary .content/raw, _get_bank_statements_available_sources) (2026-12-13) | account_statement_import_base |
| `account_statement_import_ofx` | 20.0.1.0.0 | AGPL-3 | OCA/bank-statement-import 19.0 | 19.0→20.0 (account_number, b64 str) (2026-12-13) | account_statement_import_file |
| `account_statement_import_sheet_file` | 20.0.2.0.4 | AGPL-3 | OCA/bank-statement-import 19.0 | 19.0→20.0 (account_number, b64 str) (2026-12-13) | account_statement_import_file |
| `account_tax_balance` | 20.0.1.0.0 | AGPL-3 | OCA/account-financial-reporting 20.0 | copie (2026-12-13) | account, date_range |
| `account_usability` | 20.0.1.0.0 | AGPL-3 | OCA/account-financial-tools 20.0 | copie (2026-12-13) | account |
| `agreement` | 20.0.2.2.2 | AGPL-3 | OCA/agreement porté 19→20 dans odoodoosys (13/12) | copie odoodoosys (2026-12-13) | mail |
| `agreement_project` | 20.0.1.1.1 | AGPL-3 | OCA/agreement porté 19→20 dans odoodoosys (13/12) | copie odoodoosys (2026-12-13) | agreement, project |
| `agreement_sale` | 20.0.1.1.1 | AGPL-3 | OCA/agreement porté 19→20 dans odoodoosys (13/12) | copie odoodoosys (2026-12-13) | sale_management, agreement |
| `base_technical_features` | 20.0.1.0.0 | AGPL-3 | OCA/server-ux 20.0 | copie (2026-12-13) | base |
| `contract` | 20.0.1.7.2 | AGPL-3 | OCA/contract porté 19→20 dans odoodoosys (13/12) | copie odoodoosys (2026-12-13) | base, account, product, portal |
| `contract_line_successor` | 20.0.1.0.2 | AGPL-3 | OCA/contract porté 19→20 dans odoodoosys (13/12) | copie odoodoosys (2026-12-13) | contract |
| `contract_sale` | 20.0.1.0.0 | AGPL-3 | OCA/contract porté 19→20 dans odoodoosys (13/12) | copie odoodoosys (2026-12-13) | sale, contract |
| `contract_termination` | 20.0.1.0.2 | AGPL-3 | OCA/contract porté 19→20 dans odoodoosys (13/12) | copie odoodoosys (2026-12-13) | contract_line_successor |
| `date_range` | 20.0.1.0.1 | LGPL-3 | OCA/server-ux 20.0 | copie (2026-12-13) | web |
| `dms` | 20.0.1.0.6 | LGPL-3 | OCA/dms 20.0 | copie (2026-12-13) | mail, http_routing, onboarding, portal, base, web |
| `dms_auto_classification` | 20.0.1.0.0 | AGPL-3 | OCA/dms 20.0 | copie (2026-12-13) | dms |
| `dms_field` | 20.0.1.0.0 | LGPL-3 | OCA/dms 20.0 | copie (2026-12-13) | dms |
| `fs_attachment` | 20.0.1.0.0 | AGPL-3 | OCA/storage PR 679 porté dans odoodoosys | copie odoodoosys 05/12 (2026-12-13) | fs_storage |
| `fs_folder` | 20.0.2.0.0 | LGPL-3 | OCA/storage 20.0 (copie 18.0 non installable) | 18.0→20.0 (Owl 3, http.stream, chargeur de test local) (2026-12-13) | fs_storage |
| `fs_folder_webdav` | 20.0.1.0.0 | AGPL-3 | OCA/storage 20.0 (copie 18.0 non installable) | 18.0→20.0, testé contre Nextcloud (2026-12-13) | fs_folder |
| `fs_storage` | 20.0.1.0.0 | LGPL-3 | OCA/storage 20.0 | copie (2026-12-13) | base, base_sparse_field |
| `helpdesk_mgmt` | 20.0.1.4.0 | AGPL-3 | OCA/helpdesk porté 19→20 dans odoodoosys | copie odoodoosys (2026-12-13) | mail, portal |
| `helpdesk_mgmt_project` | 20.0.1.0.0 | AGPL-3 | OCA/helpdesk porté 19→20 dans odoodoosys | copie odoodoosys (2026-12-13) | helpdesk_mgmt, project |
| `helpdesk_type` | 20.0.1.1.0 | AGPL-3 | OCA/helpdesk porté 19→20 dans odoodoosys | copie odoodoosys (2026-12-13) | helpdesk_mgmt |
| `mis_builder` | 20.0.1.2.2 | AGPL-3 | OCA/mis-builder 19.0 | 19.0→20.0 (Owl 3, _read_group, ir.access.csv) (2026-12-13) | account, board, report_xlsx, date_range |
| `mis_builder_budget` | 20.0.1.0.1 | AGPL-3 | OCA/mis-builder 19.0 | 19.0→20.0 (2026-12-13) | mis_builder, account |
| `mis_builder_cash_flow` | 20.0.1.0.1 | AGPL-3 | OCA/account-financial-reporting 19.0 | 19.0→20.0 (2026-12-13) | mis_builder |
| `payroll` | 20.0.1.0.2 | LGPL-3 | OCA/payroll 19.0 (branche 20.0 vide ; le payroll Doosys 18 = OCA 18.0.1.4.0 non modifié) | 19.0→20.0 (ir.access.csv, get_bool, icônes Material, congés : hr.leave.type → hr.work.entry.type, list_leaves → _leave_intervals_batch, calendar.tz supprimé, tests) (2026-12-13) | hr_holidays, mail |
| `payroll_account` | 20.0.1.0.0 | LGPL-3 | OCA/payroll 19.0 | 19.0→20.0 (ir.access.csv, test : res.bank supprimé, account_number) (2026-12-13) | payroll, account |
| `product_contract` | 20.0.2.0.1 | AGPL-3 | OCA/contract porté 19→20 dans odoodoosys (13/12) | copie odoodoosys (2026-12-13) | product, contract_termination, sale |
| `project_task_default_stage` | 20.0.1.0.0 | AGPL-3 | OCA/project 20.0 | copie (2026-12-13) | project |
| `queue_job` | 20.0.1.0.0 | LGPL-3 | OCA/queue 20.0 | copie (2026-12-13) | mail, base_sparse_field, web |
| `report_xlsx` | 20.0.1.0.1 | AGPL-3 | OCA/reporting-engine 20.0 | copie (2026-12-13) | base, web |
| `report_xlsx_helper` | 20.0.1.0.0 | AGPL-3 | OCA/reporting-engine 20.0 | copie (2026-12-13) | report_xlsx |
| `server_action_mass_edit` | 20.0.1.0.0 | AGPL-3 | OCA/server-ux 20.0 | copie (2026-12-13) | base |
| `web_environment_ribbon` | 20.0.1.0.0 | AGPL-3 | OCA/web 20.0 | copie (2026-12-13) | web |
| `web_responsive` | 20.0.1.0.1 | LGPL-3 | OCA/web 20.0 | copie (2026-12-13) | web, web_tour, mail |

57 modules.
