# -*- coding: utf-8 -*-
"""Table unique des états de synthèse CGNC (Bilan actif, Bilan passif, CPC,
ESG, tableau des immobilisations) : rubriques, préfixes de comptes et formules.

C'est la **seule source de vérité** des préfixes de comptes :

* ``tools/gen_mis_report_xml.py`` en génère les gabarits ``mis.report``
  (``data/mis_report_cgnc.xml``) ;
* le modèle ``balance.doosys.cgnc`` s'en sert pour relire les valeurs d'un
  rapport mis_builder cellule par cellule (``declaration_is`` → liasse SIMPL-IS) ;
* un test vérifie que les gabarits installés correspondent à cette table.

Les expressions sont écrites dans la syntaxe de mis_builder : ``balp[211%]`` est
la variation (débit − crédit) des comptes dont le code commence par 211 sur la
période de la colonne (exercice N ou N-1), écritures comptabilisées seulement :
exactement ce que calculait ``BALANCE_DOOSYS("211", année)`` dans le tableur
18.0. Les références entre lignes utilisent le code du KPI (``ba8``) et, pour les
états à sous-KPI, ``ba8.brut``.

Les numéros de ligne (``row``) et les lettres de colonne (``columns``) sont ceux
des feuilles du gabarit de tableur 18.0 (``rapports_bilan_cpc.json``) : la
correspondance DGI de ``declaration_is`` (``mapping_dgi.py``) est indexée par
ces cellules (``C8``…).

Toute formule d'origine jugée douteuse est reproduite telle quelle et listée
dans ``DIVERGENCES`` / ``DOUTES`` (voir docs/portage/2026-12-13-lot5-balance-is.md).
"""

NONE = "AccountingNone"

# Styles (xmlids de data/mis_report_style.xml)
STYLE_SECTION = "style_cgnc_section"
STYLE_TOTAL = "style_cgnc_total"
STYLE_DETAIL = "style_cgnc_detail"
STYLE_RESULT = "style_cgnc_result"


def _bal(prefix):
    return "balp[%s%%]" % prefix


def _neg(prefix):
    return "-balp[%s%%]" % prefix


def _sum(code, rows):
    return " + ".join("%s%d" % (code, r) for r in rows)


# ---------------------------------------------------------------------------
# Bilan actif : colonnes C = Brut N, D = Amortissements et provisions N,
# E = Net N, F = Net N-1 (feuille « Bilan Actif »)
# ---------------------------------------------------------------------------
# Formule d'origine (18.0) : D = -solde(28xx/29xx) (positif quand ces comptes sont
# créditeurs) et Net = Brut + D, soit Brut **plus** les amortissements ; la colonne
# N-1 (F) suivait la même logique (brut - solde). Le CGNC attend Net = Brut - D.
# Reproduit tel quel (voir DOUTES) ; passer ce drapeau à True puis régénérer le XML
# (tools/gen_mis_report_xml.py) pour corriger, après confirmation de l'auteur d'origine.
NET_EQUALS_BRUT_MINUS_AMORT = False


def _actif_detail(row, label, brut, amort=()):
    """Ligne de détail : brut = préfixe d'actif, amort = préfixes 28xx/29xx/39xx."""
    expr_brut = _bal(brut)
    if amort:
        expr_amort = "-" + " - ".join(_bal(p) for p in amort)
        op = " + " if NET_EQUALS_BRUT_MINUS_AMORT else " - "
        expr_net = _bal(brut) + "".join(op + _bal(p) for p in amort)
    else:
        expr_amort = NONE
        expr_net = _bal(brut)
    return dict(row=row, code="ba%d" % row, label=label, style=STYLE_DETAIL,
                expr={"brut": expr_brut, "amort": expr_amort, "net": expr_net})


def _actif_total(row, label, rows, style=STYLE_TOTAL):
    return dict(row=row, code="ba%d" % row, label=label, style=style, expr=_sum("ba", rows))


BILAN_ACTIF = dict(
    code="ba",
    name="Bilan actif (CGNC)",
    sheet="Bilan Actif",
    tableau_dgi=2,
    xmlid="mis_report_bilan_actif",
    landscape=True,
    subkpis=[("brut", "Brut"), ("amort", "Amortissements et provisions"), ("net", "Net")],
    # colonne du tableur -> (période, sous-KPI)
    columns={"C": ("n", "brut"), "D": ("n", "amort"), "E": ("n", "net"), "F": ("n1", "net")},
    periods=[("n", "Exercice N", None), ("n1", "Exercice N-1", ["net"])],
    rows=[
        _actif_total(7, "IMMOBILISATIONS EN NON VALEURS (A)", [8, 9, 10]),
        _actif_detail(8, "Frais préliminaires", "211", ["2811"]),
        _actif_detail(9, "Charges à répartir sur plusieurs exercices", "212", ["2812"]),
        _actif_detail(10, "Primes de remboursement des obligations", "213", ["2813"]),
        _actif_total(11, "IMMOBILISATIONS INCORPORELLES (B)", [12, 13, 14, 15]),
        _actif_detail(12, "Immobilisations en recherche et développement", "221", ["2821", "2921"]),
        _actif_detail(13, "Brevets, marques, droits et valeurs similaires", "222", ["2822", "2922"]),
        _actif_detail(14, "Fonds commercial", "223", ["2823", "2923"]),
        _actif_detail(15, "Autres immobilisations incorporelles", "228", ["2828", "2928"]),
        _actif_total(16, "IMMOBILISATIONS CORPORELLES (C)", list(range(17, 24))),
        _actif_detail(17, "Terrains", "231", ["2831", "2931"]),
        _actif_detail(18, "Constructions", "232", ["2832", "2932"]),
        _actif_detail(19, "Installations techniques, matériel et outillage", "233", ["2833", "2933"]),
        _actif_detail(20, "Matériel de transport", "234", ["2834", "2934"]),
        _actif_detail(21, "Mobilier, matériel de bureau et aménagements divers", "235", ["2835", "2935"]),
        _actif_detail(22, "Autres immobilisations corporelles", "238", ["2838", "2938"]),
        _actif_detail(23, "Immobilisations corporelles en cours", "239", ["2839", "2939"]),
        _actif_total(24, "IMMOBILISATIONS FINANCIÈRES (D)", [25, 26, 27, 28]),
        _actif_detail(25, "Prêts immobilisés", "241", ["2941"]),
        _actif_detail(26, "Autres créances financières", "248", ["2948"]),
        _actif_detail(27, "Titres de participation", "251", ["2951"]),
        _actif_detail(28, "Autres titres immobilisés", "258", ["2958"]),
        _actif_total(29, "ÉCARTS DE CONVERSION - ACTIF (E)", [30, 31]),
        _actif_detail(30, "Diminution des créances immobilisées", "271"),
        _actif_detail(31, "Augmentation des dettes de financement", "272"),
        _actif_total(32, "TOTAL I (A+B+C+D+E)", [7, 11, 16, 24, 29], STYLE_RESULT),
        _actif_total(34, "STOCKS (F)", list(range(35, 40))),
        _actif_detail(35, "Marchandises", "311", ["3911"]),
        _actif_detail(36, "Matières et fournitures consommables", "312", ["3912"]),
        _actif_detail(37, "Produits en cours", "313", ["3913"]),
        _actif_detail(38, "Produits intermédiaires et produits résiduels", "314", ["3914"]),
        _actif_detail(39, "Produits finis", "315", ["3915"]),
        _actif_total(40, "CRÉANCES DE L'ACTIF CIRCULANT (G)", list(range(41, 48))),
        _actif_detail(41, "Fournisseurs débiteurs, avances et acomptes", "341", ["3941"]),
        _actif_detail(42, "Clients et comptes rattachés", "342", ["3942"]),
        _actif_detail(43, "Personnel", "343", ["3943"]),
        _actif_detail(44, "État", "345", ["3945"]),
        _actif_detail(45, "Comptes d'associés", "346", ["3946"]),
        _actif_detail(46, "Autres débiteurs", "348", ["3948"]),
        _actif_detail(47, "Comptes de régularisation - Actif", "349", ["3949"]),
        dict(_actif_detail(48, "TITRES ET VALEURS DE PLACEMENT (H)", "35", ["395"]), style=STYLE_TOTAL),
        dict(_actif_detail(49, "ÉCARTS DE CONVERSION - ACTIF (I) (éléments circulants)", "37"), style=STYLE_TOTAL),
        _actif_total(51, "TOTAL II (F+G+H+I)", [34, 40, 48, 49], STYLE_RESULT),
        _actif_total(53, "TRÉSORERIE - ACTIF", [54, 55, 56]),
        _actif_detail(54, "Chèques et valeurs à encaisser", "511", ["5911"]),
        _actif_detail(55, "Banques, TG et CCP", "514", ["5914"]),
        _actif_detail(56, "Caisse, régies d'avances et accréditifs", "516", ["5916"]),
        _actif_total(57, "TOTAL III", [53], STYLE_RESULT),
        _actif_total(59, "TOTAL GÉNÉRAL I+II+III", [32, 51, 57], STYLE_RESULT),
    ],
)


# ---------------------------------------------------------------------------
# Bilan passif : colonnes C = N, D = N-1 (feuille « Bilan Passif »)
# ---------------------------------------------------------------------------
def _passif(row, label, expr, style=STYLE_DETAIL):
    return dict(row=row, code="bp%d" % row, label=label, style=style, expr=expr)


BILAN_PASSIF = dict(
    code="bp",
    name="Bilan passif (CGNC)",
    sheet="Bilan Passif",
    tableau_dgi=1,
    xmlid="mis_report_bilan_passif",
    landscape=False,
    subkpis=[],
    columns={"C": ("n", None), "D": ("n1", None)},
    periods=[("n", "Exercice N", None), ("n1", "Exercice N-1", None)],
    rows=[
        _passif(7, "CAPITAUX PROPRES", NONE, STYLE_SECTION),
        _passif(8, "Capital social ou personnel (1)", _neg("111")),
        _passif(9, "Moins : actionnaires, capital souscrit non appelé", _neg("1119")),
        _passif(12, "Prime d'émission, de fusion, d'apport", _neg("112")),
        _passif(13, "Écarts de réévaluation", _neg("113")),
        _passif(14, "Réserve légale", _neg("114")),
        _passif(15, "Autres réserves", _neg("115")),
        _passif(16, "Report à nouveau (2)", _neg("116")),
        _passif(17, "Résultats nets en instance d'affectation (2)", _neg("118")),
        _passif(18, "Résultat net de l'exercice (2)", "-balp[7%] - balp[6%]"),
        _passif(19, "Total des capitaux propres (A)", _sum("bp", [8, 9, 12, 13, 14, 15, 16, 17, 18]), STYLE_TOTAL),
        _passif(20, "CAPITAUX PROPRES ASSIMILÉS (B)", _sum("bp", [21, 22]), STYLE_TOTAL),
        _passif(21, "Subventions d'investissement", _neg("131")),
        _passif(22, "Provisions réglementées", _neg("135")),
        _passif(23, "DETTES DE FINANCEMENT (C)", _sum("bp", [24, 25]), STYLE_TOTAL),
        _passif(24, "Emprunts obligataires", _neg("141")),
        _passif(25, "Autres dettes de financement", _neg("148")),
        _passif(26, "PROVISIONS DURABLES POUR RISQUES ET CHARGES (D)", _sum("bp", [27, 28]), STYLE_TOTAL),
        _passif(27, "Provisions pour risques", _neg("151")),
        _passif(28, "Provisions pour charges", _neg("155")),
        _passif(29, "COMPTES DE LIAISON DES ÉTABLISSEMENTS ET SUCCURSALES", NONE, STYLE_SECTION),
        _passif(30, "ÉCARTS DE CONVERSION - PASSIF (E)", _sum("bp", [31, 32]), STYLE_TOTAL),
        _passif(31, "Augmentation des créances immobilisées", _neg("171")),
        _passif(32, "Diminution des dettes de financement", _neg("172")),
        _passif(33, "TOTAL I (A+B+C+D+E+F)", _sum("bp", [19, 20, 23, 26, 30]), STYLE_RESULT),
        _passif(35, "DETTES DU PASSIF CIRCULANT (F)", _sum("bp", list(range(36, 44))), STYLE_TOTAL),
        _passif(36, "Fournisseurs et comptes rattachés", _neg("441")),
        _passif(37, "Clients créditeurs, avances et acomptes", _neg("442")),
        _passif(38, "Personnel", _neg("443")),
        _passif(39, "Organismes sociaux", _neg("444")),
        _passif(40, "État", _neg("445")),
        _passif(41, "Comptes d'associés", _neg("446")),
        _passif(42, "Autres créanciers", _neg("447")),
        _passif(43, "Comptes de régularisation - Passif", _neg("448")),
        _passif(44, "AUTRES PROVISIONS POUR RISQUES ET CHARGES (G)", _neg("45"), STYLE_TOTAL),
        _passif(45, "ÉCARTS DE CONVERSION - PASSIF (H) (éléments circulants)", _neg("47"), STYLE_TOTAL),
        _passif(46, "TOTAL II (F+G+H)", _sum("bp", [35, 44, 45]), STYLE_RESULT),
        _passif(48, "TRÉSORERIE - PASSIF", _sum("bp", [49, 50, 51]), STYLE_TOTAL),
        # Signe d'origine conservé (voir DOUTES) : comptes créditeurs lus sans inversion.
        _passif(49, "Crédits d'escompte", _bal("552")),
        _passif(50, "Crédits de trésorerie", _bal("553")),
        _passif(51, "Banques (soldes créditeurs)", _bal("554")),
        _passif(52, "TOTAL III", "bp48", STYLE_RESULT),
        _passif(54, "TOTAL GÉNÉRAL I+II+III", _sum("bp", [33, 46, 52]), STYLE_RESULT),
    ],
)


# ---------------------------------------------------------------------------
# CPC : colonnes D = opérations propres à l'exercice (N), E = opérations
# concernant les exercices précédents (comptes …8, N), F = totaux N (= D + E),
# G = totaux N-1 (feuille « CPC »)
# ---------------------------------------------------------------------------
def _cpc_detail(row, label, sign, total, precedents):
    """``total`` et ``precedents`` : listes de préfixes ; sign = '-' pour les
    produits (comptes créditeurs), '' pour les charges."""
    def balsum(prefixes):
        s = " + ".join(_bal(p) for p in prefixes)
        return "-(%s)" % s if (sign == "-" and len(prefixes) > 1) else (sign + s if sign else s)

    expr_total = balsum(total)
    expr_prec = balsum(precedents)
    # D = F - E
    expr_propres = "(%s) - (%s)" % (expr_total, expr_prec)
    return dict(row=row, code="cpc%d" % row, label=label, style=STYLE_DETAIL,
                expr={"propres": expr_propres, "precedents": expr_prec, "total": expr_total})


def _cpc_total(row, label, rows, style=STYLE_TOTAL):
    return dict(row=row, code="cpc%d" % row, label=label, style=style, expr=_sum("cpc", rows))


def _cpc_result(row, label, expr_total, style=STYLE_RESULT):
    """Ligne de résultat : seule la colonne « Totaux » est renseignée."""
    return dict(row=row, code="cpc%d" % row, label=label, style=style,
                expr={"propres": NONE, "precedents": NONE, "total": expr_total})


def _cpc_section(row, label):
    return dict(row=row, code="cpc%d" % row, label=label, style=STYLE_SECTION,
                expr={"propres": NONE, "precedents": NONE, "total": NONE})


CPC = dict(
    code="cpc",
    name="Compte de produits et charges (CGNC)",
    sheet="CPC",
    tableau_dgi=6,
    xmlid="mis_report_cpc",
    landscape=True,
    subkpis=[("propres", "Propres à l'exercice"),
             ("precedents", "Exercices précédents"),
             ("total", "Totaux de l'exercice")],
    columns={"D": ("n", "propres"), "E": ("n", "precedents"), "F": ("n", "total"), "G": ("n1", "total")},
    periods=[("n", "Exercice N", None), ("n1", "Exercice N-1", ["total"])],
    rows=[
        _cpc_section(9, "I. PRODUITS D'EXPLOITATION"),
        _cpc_detail(10, "Ventes de marchandises (en l'état)", "-", ["711"], ["7118"]),
        _cpc_detail(11, "Ventes de biens et services produits", "-", ["712"], ["7128"]),
        _cpc_total(12, "Chiffre d'affaires", [10, 11]),
        _cpc_detail(13, "Variation de stocks de produits (1)", "-", ["713"], ["7138"]),
        _cpc_detail(14, "Immobilisations produites par l'entreprise pour elle-même", "-", ["714"], ["7148"]),
        _cpc_detail(15, "Subventions d'exploitation", "-", ["716"], ["7168"]),
        _cpc_detail(16, "Autres produits d'exploitation", "-", ["718"], ["7188"]),
        _cpc_detail(17, "Reprises d'exploitation, transferts de charges", "-", ["719"], ["7198"]),
        _cpc_total(18, "Total I", [12, 13, 14, 15, 16, 17], STYLE_RESULT),
        _cpc_section(19, "II. CHARGES D'EXPLOITATION"),
        _cpc_detail(20, "Achats revendus (2) de marchandises", "", ["611"], ["6118"]),
        _cpc_detail(21, "Achats consommés (2) de matières et fournitures", "", ["612"], ["6128"]),
        _cpc_detail(22, "Autres charges externes", "", ["613", "614"], ["6138", "6148"]),
        _cpc_detail(23, "Impôts et taxes", "", ["616"], ["6168"]),
        _cpc_detail(24, "Charges de personnel", "", ["617"], ["6178"]),
        _cpc_detail(25, "Autres charges d'exploitation", "", ["618"], ["6188"]),
        _cpc_detail(26, "Dotations d'exploitation", "", ["619"], ["6198"]),
        _cpc_total(27, "Total II", list(range(20, 27)), STYLE_RESULT),
        _cpc_result(28, "III. RÉSULTAT D'EXPLOITATION (I-II)", "cpc18.total - cpc27.total"),
        _cpc_section(29, "IV. PRODUITS FINANCIERS"),
        _cpc_detail(30, "Produits des titres de participation et autres titres immobilisés", "-", ["732"], ["7328"]),
        _cpc_detail(31, "Gains de change", "-", ["733"], ["7338"]),
        _cpc_detail(32, "Intérêts et autres produits financiers", "-", ["738"], ["7388"]),
        _cpc_detail(33, "Reprises financières, transferts de charges", "-", ["739"], ["7398"]),
        _cpc_total(34, "Total IV", [30, 31, 32, 33], STYLE_RESULT),
        _cpc_section(35, "V. CHARGES FINANCIÈRES"),
        # Préfixes d'origine conservés (voir DOUTES) : 6338 pour les intérêts, 6398 en total des dotations.
        _cpc_detail(36, "Charges d'intérêts", "", ["631"], ["6338"]),
        _cpc_detail(37, "Pertes de change", "", ["633"], ["6338"]),
        _cpc_detail(38, "Autres charges financières", "", ["638"], ["6388"]),
        _cpc_detail(39, "Dotations financières", "", ["6398"], ["6398"]),
        _cpc_total(40, "Total V", [36, 37, 38, 39], STYLE_RESULT),
        _cpc_result(41, "VI. RÉSULTAT FINANCIER (IV-V)", "cpc34.total - cpc40.total"),
        # Formule d'origine conservée : III + V (et non III + VI), voir DOUTES.
        _cpc_result(42, "VII. RÉSULTAT COURANT (III+VI)", "cpc28.total + cpc40.total"),
        _cpc_result(53, "VII. RÉSULTAT COURANT (report)", "cpc42.total", STYLE_TOTAL),
        _cpc_section(54, "VIII. PRODUITS NON COURANTS"),
        _cpc_detail(55, "Produits des cessions d'immobilisations", "-", ["751"], ["7518"]),
        _cpc_detail(56, "Subventions d'équilibre", "-", ["756"], ["7568"]),
        _cpc_detail(57, "Reprises sur subventions d'investissement", "-", ["757"], ["7578"]),
        _cpc_detail(58, "Autres produits non courants", "-", ["758"], ["7588"]),
        _cpc_detail(59, "Reprises non courantes, transferts de charges", "-", ["759"], ["7598"]),
        _cpc_total(60, "Total VIII", [55, 56, 57, 58, 59], STYLE_RESULT),
        _cpc_section(61, "IX. CHARGES NON COURANTES"),
        _cpc_detail(62, "Valeurs nettes d'amortissements des immobilisations cédées", "", ["651"], ["6518"]),
        _cpc_detail(63, "Subventions accordées", "", ["656"], ["6568"]),
        _cpc_detail(64, "Autres charges non courantes", "", ["658"], ["6588"]),
        # Préfixe d'origine conservé (6598 en total, voir DOUTES).
        _cpc_detail(65, "Dotations non courantes aux amortissements et aux provisions", "", ["6598"], ["6598"]),
        _cpc_total(66, "Total IX", [62, 63, 64, 65], STYLE_RESULT),
        _cpc_result(67, "X. RÉSULTAT NON COURANT (VIII-IX)", "cpc60.total - cpc66.total"),
        _cpc_result(68, "XI. RÉSULTAT AVANT IMPÔTS (VII+X)", "cpc42.total + cpc67.total"),
        _cpc_detail(69, "XII. IMPÔTS SUR LES RÉSULTATS", "", ["670"], ["6708"]),
        _cpc_result(70, "XIII. RÉSULTAT NET (XI-XII)", "cpc68.total - cpc69.total"),
        _cpc_result(72, "XIV. TOTAL DES PRODUITS (I+IV+VIII)", "cpc18.total + cpc34.total + cpc60.total", STYLE_TOTAL),
        _cpc_result(73, "XV. TOTAL DES CHARGES (II+V+IX+XII)",
                    "cpc27.total + cpc40.total + cpc66.total + cpc69.total", STYLE_TOTAL),
        _cpc_result(74, "XVI. RÉSULTAT NET (total des produits - total des charges)", "cpc72.total - cpc73.total"),
    ],
)
# La ligne XII (69) est une ligne de détail (colonnes D/E/F renseignées) mais
# s'affiche en résultat.
for _r in CPC["rows"]:
    if _r["row"] == 69:
        _r["style"] = STYLE_RESULT


# ---------------------------------------------------------------------------
# ESG (T05) : colonnes E = N, F = N-1 (feuille « T05 »)
# ---------------------------------------------------------------------------
def _esg(row, label, expr, style=STYLE_DETAIL):
    return dict(row=row, code="esg%d" % row, label=label, style=style, expr=expr)


ESG = dict(
    code="esg",
    name="État des soldes intermédiaires de gestion (CGNC)",
    sheet="T05",
    tableau_dgi=32,
    xmlid="mis_report_esg",
    landscape=False,
    subkpis=[],
    columns={"E": ("n", None), "F": ("n1", None)},
    periods=[("n", "Exercice N", None), ("n1", "Exercice N-1", None)],
    rows=[
        _esg(4, "I. TABLEAU DE FORMATION DU RÉSULTAT (T.F.R.)", NONE, STYLE_SECTION),
        _esg(6, "1. Ventes de marchandises (en l'état)", _neg("711")),
        _esg(7, "2. Achats revendus de marchandises", _bal("611")),
        _esg(8, "I. MARGE BRUTE SUR VENTES EN L'ÉTAT", "esg6 - esg7", STYLE_TOTAL),
        _esg(9, "II. PRODUCTION DE L'EXERCICE (3+4+5)", _sum("esg", [10, 11, 12]), STYLE_TOTAL),
        _esg(10, "3. Ventes de biens et services produits", _neg("712")),
        _esg(11, "4. Variation de stocks de produits", _neg("713")),
        _esg(12, "5. Immobilisations produites par l'entreprise pour elle-même", _neg("714")),
        _esg(13, "III. CONSOMMATION DE L'EXERCICE (6+7)", _sum("esg", [14, 15]), STYLE_TOTAL),
        _esg(14, "6. Achats consommés de matières et fournitures", _bal("612")),
        _esg(15, "7. Autres charges externes", _bal("613") + " + " + _bal("614")),
        _esg(16, "IV. VALEUR AJOUTÉE (I+II-III)", "esg8 + esg9 - esg13", STYLE_TOTAL),
        _esg(17, "8. Subventions d'exploitation", _neg("716")),
        _esg(18, "9. Impôts et taxes", _bal("616")),
        _esg(19, "10. Charges de personnel", _bal("617")),
        _esg(20, "V. EXCÉDENT BRUT (ou INSUFFISANCE BRUTE) D'EXPLOITATION", "esg16 + esg17 - esg18 - esg19", STYLE_TOTAL),
        _esg(21, "11. Autres produits d'exploitation", _neg("718")),
        _esg(22, "12. Autres charges d'exploitation", _bal("618")),
        _esg(23, "13. Reprises d'exploitation, transferts de charges", _neg("719")),
        _esg(24, "14. Dotations d'exploitation", _bal("619")),
        _esg(25, "VI. RÉSULTAT D'EXPLOITATION (+ ou -)", "esg20 + esg21 - esg22 + esg23 - esg24", STYLE_RESULT),
        _esg(26, "VII. RÉSULTAT FINANCIER", "-balp[73%] - balp[63%]", STYLE_RESULT),
        _esg(27, "VIII. RÉSULTAT COURANT (+ ou -)", "esg25 + esg26", STYLE_RESULT),
        _esg(28, "IX. RÉSULTAT NON COURANT (+ ou -)", "-balp[75%] - balp[65%]", STYLE_RESULT),
        _esg(29, "15. Impôts sur les résultats", _bal("67")),
        _esg(30, "X. RÉSULTAT NET DE L'EXERCICE (+ ou -)", "esg27 + esg28 - esg29", STYLE_RESULT),
        _esg(32, "II. CAPACITÉ D'AUTOFINANCEMENT (C.A.F.) - AUTOFINANCEMENT", NONE, STYLE_SECTION),
        _esg(33, "1. Résultat net de l'exercice (+ ou -)", "esg30", STYLE_TOTAL),
        _esg(34, "Bénéfice (+)", "max(esg30, 0)"),
        _esg(35, "Perte (-)", "max(-esg30, 0)"),
        _esg(36, "2. Dotations d'exploitation (hors actif et passif circulants)", _bal("619") + " - " + _bal("6196")),
        _esg(37, "3. Dotations financières (hors actif et passif circulants)", _bal("639") + " - " + _bal("6396")),
        _esg(38, "4. Dotations non courantes (hors actif et passif circulants)", _bal("659") + " - " + _bal("65963")),
        _esg(39, "5. Reprises d'exploitation (hors actif et passif circulants)",
             _neg("719") + " + " + _bal("7196") + " + " + _bal("7197")),
        _esg(40, "6. Reprises financières (hors actif et passif circulants)",
             _neg("739") + " + " + _bal("7396") + " + " + _bal("7397")),
        # Préfixes d'origine conservés (757 / 75963 / 7597, voir DOUTES).
        _esg(41, "7. Reprises non courantes (hors actif et passif circulants)",
             _neg("757") + " + " + _bal("75963") + " + " + _bal("7597")),
        _esg(42, "8. Produits des cessions d'immobilisations", _neg("751")),
        _esg(43, "9. Valeurs nettes d'amortissements des immobilisations cédées", _bal("651")),
        _esg(44, "I. CAPACITÉ D'AUTOFINANCEMENT (C.A.F.)",
             "esg34 - esg35 + esg36 + esg37 + esg38 - esg39 - esg40 - esg41 - esg42 + esg43", STYLE_RESULT),
        _esg(45, "10. Distributions de bénéfices (saisie, 0 par défaut)", "0"),
        _esg(46, "II. AUTOFINANCEMENT", "esg44 - esg45", STYLE_RESULT),
    ],
)


# ---------------------------------------------------------------------------
# T04 : tableau des immobilisations autres que financières (feuille « T04 »).
# Colonnes : B = brut début (variation N-1), I = brut fin (variation N),
# C = acquisitions (par différence I - B, les saisies D..H étant à 0),
# D..H = colonnes de saisie (production, virement +, cession, retrait,
# virement -), à 0 par défaut.
# Dans mis_builder : colonne « Début d'exercice » (N-1), « Fin d'exercice » (N)
# et colonne de comparaison « Acquisitions » (fin - début).
# ---------------------------------------------------------------------------
def _t04(row, label, prefix):
    return dict(row=row, code="t04_%d" % row, label=label, style=STYLE_DETAIL, expr=_bal(prefix))


def _t04_total(row, label, rows, style=STYLE_TOTAL):
    return dict(row=row, code="t04_%d" % row, label=label, style=style,
                expr=" + ".join("t04_%d" % r for r in rows))


T04 = dict(
    code="t04",
    name="Tableau des immobilisations autres que financières (CGNC)",
    sheet="T04",
    tableau_dgi=11,
    xmlid="mis_report_t04",
    landscape=False,
    subkpis=[],
    columns={"B": ("n1", None), "I": ("n", None), "C": ("diff",),
             "D": ("zero",), "E": ("zero",), "F": ("zero",), "G": ("zero",), "H": ("zero",)},
    periods=[("n1", "Montant brut début d'exercice", None),
             ("n", "Montant brut fin d'exercice", None),
             ("cmp", "Acquisitions (fin - début)", None)],
    compare_method="diff",
    rows=[
        _t04_total(5, "IMMOBILISATIONS EN NON-VALEURS", [6, 7, 8]),
        _t04(6, "Frais préliminaires", "211"),
        _t04(7, "Charges à répartir sur plusieurs exercices", "212"),
        _t04(8, "Primes de remboursement des obligations", "213"),
        _t04_total(12, "IMMOBILISATIONS INCORPORELLES", [13, 14, 15, 16]),
        _t04(13, "Immobilisations en recherche et développement", "221"),
        _t04(14, "Brevets, marques, droits et valeurs similaires", "222"),
        _t04(15, "Fonds commercial", "223"),
        _t04(16, "Autres immobilisations incorporelles", "228"),
        _t04_total(17, "IMMOBILISATIONS CORPORELLES", list(range(18, 25))),
        _t04(18, "Terrains", "231"),
        _t04(19, "Constructions", "232"),
        _t04(20, "Installations techniques, matériel et outillage", "233"),
        _t04(21, "Matériel de transport", "234"),
        _t04(22, "Mobilier, matériel de bureau et aménagements divers", "235"),
        _t04(23, "Autres immobilisations corporelles", "238"),
        _t04(24, "Immobilisations corporelles en cours", "239"),
        _t04_total(25, "TOTAL", [5, 12, 17], STYLE_RESULT),
    ],
)

STATEMENTS = {s["code"]: s for s in (BILAN_ACTIF, BILAN_PASSIF, CPC, ESG, T04)}
STATEMENT_ORDER = ["ba", "bp", "cpc", "esg", "t04"]

# Tableau DGI (id) -> code d'état
TABLEAU_DGI_TO_CODE = {s["tableau_dgi"]: code for code, s in STATEMENTS.items()}


def kpi_name(code, row):
    """Nom du KPI mis_builder d'une ligne du tableur d'origine."""
    return "%s_%d" % (code, row) if code == "t04" else "%s%d" % (code, row)


def iter_kpis(statement):
    """Itère (code KPI, libellé, style, expressions) ; expressions = dict
    sous-KPI -> expression (ou {None: expression} si pas de sous-KPI)."""
    for row in statement["rows"]:
        expr = row["expr"]
        if isinstance(expr, dict):
            yield row["code"], row["label"], row["style"], expr, True
        else:
            yield row["code"], row["label"], row["style"], {None: expr}, False


# ---------------------------------------------------------------------------
# Écarts avec le gabarit 18.0 et formules d'origine douteuses (documentation)
# ---------------------------------------------------------------------------
# Cellules du gabarit 18.0 dont la formule N-1 (ou « exercices précédents »)
# différait de la formule N : mis_builder évalue la même expression dans chaque
# colonne, la formule N l'emporte.
DIVERGENCES = [
    ("Bilan Actif", "D10/E10", "amortissement des primes de remboursement lu sans signe « - » (D10) et net = brut + amort "
     "(E10) alors que F10 = brut - amort : signe harmonisé sur F10 (amort = -balp[2813%])"),
    ("Bilan Passif", "D22", "N-1 lisait 131 (subventions) au lieu de 135 (provisions réglementées) : 135 pour N et N-1"),
    ("Bilan Passif", "D25", "N-1 lisait 141 au lieu de 148 : 148 pour N et N-1"),
    ("CPC", "G37", "N-1 des pertes de change lisait 631 au lieu de 633 : 633 pour N et N-1"),
    ("CPC", "G39", "N-1 des dotations financières lisait 639 sur l'exercice N : 6398 (formule N) sur N-1"),
    ("CPC", "E58", "colonne « exercices précédents » lisait 7588 sur N-1 : lue sur N comme les autres lignes"),
]

# Formules d'origine reproduites telles quelles mais probablement fausses
# (à confirmer par l'auteur d'origine ; rien n'a été changé).
DOUTES = [
    ("Bilan Actif", "E8..E56 / F8..F56", "Net = Brut + (-solde 28xx/29xx/39xx) = Brut + |amortissements| au lieu de "
     "Brut - amortissements : le total actif dépasse le total passif de 2 x les amortissements dès qu'un compte 28/29/39 "
     "est mouvementé (drapeau NET_EQUALS_BRUT_MINUS_AMORT pour corriger)"),
    ("CPC", "F42 / G42", "Résultat courant = III + V (résultat d'exploitation + charges financières) au lieu de "
     "III + VI (+ résultat financier) ; se propage à XI, XIII, et au tableau 6 (codes 11336-11339, 11411-11424)"),
    ("CPC", "E36", "« exercices précédents » des charges d'intérêts lit 6338 (pertes de change) au lieu de 6318"),
    ("CPC", "F39", "total des dotations financières lit 6398 au lieu de 639 (propres = 0)"),
    ("CPC", "F65", "total des dotations non courantes lit 6598 au lieu de 659 (propres = 0)"),
    ("Bilan Passif", "C8/C9", "capital 111 inclut déjà 1119 ; la ligne 9 (-bal 1119) est comptée une seconde fois dans A"),
    ("Bilan Passif", "C49-C51", "trésorerie passif lue sans inversion de signe (comptes créditeurs → valeurs négatives)"),
    ("Bilan Actif", "F7..F59", "les colonnes N-1 lisent la variation de l'exercice N-1 (comme N) : les à-nouveaux doivent "
     "être comptabilisés au 1er jour de chaque exercice (limite déjà connue du module 18.0)"),
    ("T05", "E41", "reprises non courantes lisent 757 (reprises sur subventions) au lieu de 759, et 75963 / 7597"),
    ("T05", "E38", "dotations non courantes : 659 - 65963 (préfixe à 5 chiffres)"),
]
