"""Génère le classeur Tableau « La loterie de la pluie » (D1 à D5) à partir du classeur de base.

Entrée  : tableau/LoterieDeLaPluie.twb (connexion SQL Server + modèle étoile + feuille D1 faits à la main)
Sortie  : tableau/LoterieDeLaPluie_v2.twb
Chaque source de données = une vue SQL Server (sql/07_vues_tableau.sql), connexion en direct à dw_pluie.
Tableaux de bord : taille fixe 1600 × 900, charte de l'ULTRAPLAN 6.1.
"""
import re
import uuid
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "LoterieDeLaPluie.twb"
OUT = ROOT / "LoterieDeLaPluie_v2.twb"

# Charte
OCRE, SARCELLE, TEXTE, FOND, GRIS, CARTE, MUTED = "#C2410C", "#0E7490", "#1F2937", "#FAF7F2", "#9CA3AF", "#FFFFFF", "#6B7280"
FONT = "Tableau Book"
FONT_B = "Tableau Semibold"
SOURCE = "Sources : FAO (FAOSTAT), Banque mondiale (pluie), Ministère de l'Agriculture · entrepôt dw_pluie (SQL Server 2025) · ETL SSIS · ISGA 2026"

W, H = 1600, 900
FS = 0.74  # échelle des polices (écran à 150 % : le texte reste dans ses cartes)


def fs(n):
    return max(8, int(round(n * FS)))


def u(px, total):
    return int(round(px * 100000 / total))


def gid():
    return "{" + str(uuid.uuid4()).upper() + "}"


# ---------------------------------------------------------------- sources de données (une vue = une source)
TYPES = {  # type SQL -> (remote-type, local-type, aggregation)
    "int": ("3", "integer", "Sum"),
    "str": ("130", "string", "Count"),
    "dec": ("131", "real", "Sum"),
    "big": ("20", "integer", "Sum"),
}

VIEWS = {
    # nom ds : (vue, [(colonne, type, rôle, légende, format)])
    "choc": ("v_tab_choc", [
        ("chute_txt", "str", "dimension", "Chute", None),
        ("avant_txt", "str", "dimension", "Avant", None),
        ("apres_txt", "str", "dimension", "Après", None),
        ("chute_pct", "dec", "measure", "Chute (%)", "n#,##0.0"),
    ]),
    "prod": ("v_tab_production", [
        ("pays", "str", "dimension", "Pays", None),
        ("iso3", "str", "dimension", "ISO3", None),
        ("region", "str", "dimension", "Région", None),
        ("culture", "str", "dimension", "Culture", None),
        ("annee", "int", "dimension", "Année", None),
        ("campagne", "str", "dimension", "Campagne", None),
        ("production_t", "dec", "measure", "Production (t)", "n#,##0"),
        ("superficie_ha", "dec", "measure", "Superficie (ha)", "n#,##0"),
        ("rendement_kg_ha", "dec", "measure", "Rendement (kg/ha)", "n#,##0"),
        ("prix_usd_t", "dec", "measure", "Prix producteur (USD/t)", "n#,##0"),
        ("classe_climat", "str", "dimension", "Classe climatique", None),
    ]),
    "carte": ("v_carte", [
        ("iso3", "str", "dimension", "ISO3", None),
        ("pays", "str", "dimension", "Pays", None),
        ("region", "str", "dimension", "Région", None),
        ("volatilite_ble_pct", "dec", "measure", "Volatilité du blé (%)", "n#,##0.0"),
        ("variabilite_pct", "dec", "measure", "Variabilité de la pluie (%)", "n#,##0.0"),
        ("pluie_moy_mm", "int", "measure", "Pluie moyenne (mm/an)", "n#,##0"),
        ("part_irriguee_pct", "dec", "measure", "Part irriguée (%)", "n#,##0.0"),
    ]),
    "lot": ("v_loterie", [
        ("pays", "str", "dimension", "Pays", None),
        ("region", "str", "dimension", "Région", None),
        ("volatilite_pct", "dec", "measure", "Volatilité de la production de blé (%)", "n#,##0.0"),
        ("variabilite_pct", "dec", "measure", "Variabilité de la pluie (%)", "n#,##0.0"),
        ("pluie_moy_mm", "int", "measure", "Pluie moyenne (mm/an)", "n#,##0"),
        ("part_irriguee_pct", "dec", "measure", "Part irriguée (%)", "n#,##0.0"),
    ]),
    "ctrl": ("v_tab_controle", [
        ("culture", "str", "dimension", "Culture", None),
        ("annee", "int", "dimension", "Année", None),
        ("campagne", "str", "dimension", "Campagne", None),
        ("production_fao_t", "dec", "measure", "Production FAO (t)", "n#,##0"),
        ("production_ministere_t", "dec", "measure", "Production ministère (t)", "n#,##0"),
        ("ecart_pct", "dec", "measure", "Écart (%)", "n#,##0.0"),
        ("statut", "str", "dimension", "Statut", None),
    ]),
    "qual": ("v_tab_qualite", [
        ("flag", "str", "dimension", "Code", None),
        ("libelle", "str", "dimension", "Code qualité FAO", None),
        ("nb_lignes", "int", "measure", "Lignes", "n#,##0"),
        ("part_pct", "dec", "measure", "Part des lignes (%)", "n#,##0.0"),
    ]),
    "etl": ("v_tab_etl", [
        ("package_name", "str", "dimension", "Package SSIS", None),
        ("duree_s", "int", "measure", "Durée (s)", "n#,##0"),
        ("lignes_lues", "big", "measure", "Lues", "n#,##0"),
        ("lignes_ecrites", "big", "measure", "Écrites", "n#,##0"),
        ("lignes_rejetees", "big", "measure", "Rejetées", "n#,##0"),
        ("statut", "str", "dimension", "Statut", None),
    ]),
}

# Champs calculés par source : (nom interne, légende, formule, rôle, type)
CALCS = {
    "lot": [("Calc_groupe", "Groupe", 'IF [pays]="Maroc" THEN "Maroc" ELSEIF [pays]="Égypte" THEN "Égypte" ELSE "Autres pays" END', "dimension", "str")],
    "carte": [("Calc_groupe", "Groupe", 'IF [pays]="Maroc" THEN "Maroc" ELSEIF [pays]="Égypte" THEN "Égypte" ELSE "Autres pays" END', "dimension", "str")],
    "prod": [
        ("Calc_fculture", "Filtre culture", "[culture] = [Parameters].[Param_culture]", "dimension", "bool"),
        ("Calc_fpays", "Filtre pays", "[pays] = [Parameters].[Param_pays]", "dimension", "bool"),
    ],
}

CULTURES = ["Amandes", "Blé", "Dattes", "Maïs", "Olives", "Oranges", "Orge", "Pommes de terre", "Raisins", "Tomates"]
PAYS = ["Algérie", "Arabie saoudite", "Chypre", "Égypte", "Espagne", "France", "Grèce", "Irak", "Iran", "Israël",
        "Italie", "Jordanie", "Liban", "Libye", "Maroc", "Portugal", "Syrie", "Tunisie", "Türkiye"]


DS_PALETTES = {  # source : [(instance, {valeur: couleur})]
    "lot": [("none:Calc_groupe:nk", {"Maroc": OCRE, "Égypte": SARCELLE, "Autres pays": GRIS})],
    "carte": [("none:Calc_groupe:nk", {"Maroc": OCRE, "Égypte": SARCELLE, "Autres pays": "#D6D3CD"})],
    "ctrl": [("none:statut:nk", {"Conforme": "#E7E2D8", "Alerte > 10 %": OCRE})],
    "prod": [(":Measure Names", {"[federated.lp_prod].[sum:production_t:qk]": "#CBD5E1",
                                 "[federated.lp_prod].[avg:prix_usd_t:qk]": OCRE})],
}


def ds_style(k):
    rules = []
    for field, mapping in DS_PALETTES.get(k, []):
        maps = chr(10).join(f"""          <map to='{c}'>
            <bucket>&quot;{escape(v)}&quot;</bucket>
          </map>""" for v, c in mapping.items())
        rules.append(f"""      <style-rule element='mark'>
        <encoding attr='color' field='[{field}]' type='palette'>
{maps}
        </encoding>
      </style-rule>""")
    if not rules:
        return ""
    # Tableau déclare aussi l'instance de champ au niveau de la source (comme [none:classe:nk] pour D1)
    inst_decl = []
    for field, mapping in DS_PALETTES.get(k, []):
        if field.startswith("none:"):
            col = field.split(":")[1]
            inst_decl.append(f"      <column-instance column='[{col}]' derivation='None' name='[{field}]' pivot='key' type='nominal' />")
    return "      <style>" + chr(10) + chr(10).join(rules) + chr(10) + "      </style>"


def ds_instances(k):
    out = []
    for field, mapping in DS_PALETTES.get(k, []):
        if field.startswith("none:"):
            col = field.split(":")[1]
            out.append(f"      <column-instance column='[{col}]' derivation='None' name='[{field}]' pivot='key' type='nominal' />")
    return chr(10).join(out)


def ds_name(k):
    return f"federated.lp_{k}"


def datasource_xml(k):
    view, cols = VIEWS[k]
    conn = f"sqlserver.lp_{k}"
    obj = f"{view}_{k.upper()}OBJ"
    recs = []
    for i, (c, t, role, cap, fmt) in enumerate(cols, 1):
        rt, lt, agg = TYPES[t]
        recs.append(f"""          <metadata-record class='column'>
            <remote-name>{c}</remote-name>
            <remote-type>{rt}</remote-type>
            <local-name>[{c}]</local-name>
            <parent-name>[{view}]</parent-name>
            <remote-alias>{c}</remote-alias>
            <ordinal>{i}</ordinal>
            <local-type>{lt}</local-type>
            <aggregation>{agg}</aggregation>
            <contains-null>true</contains-null>
            <object-id>[{obj}]</object-id>
          </metadata-record>""")
    colx = []
    for c, t, role, cap, fmt in cols:
        lt = TYPES[t][1]
        typ = "nominal" if role == "dimension" and lt == "string" else ("ordinal" if role == "dimension" else "quantitative")
        extra = f" default-format={quoteattr(fmt)}" if fmt else ""
        sem = " semantic-role='[Country].[ISO3166_3]'" if c == "iso3" else ""
        colx.append(f"      <column caption={quoteattr(cap)} datatype='{lt}'{extra} name='[{c}]' role='{role}'{sem} type='{typ}' />")
    for name, cap, formula, role, t in CALCS.get(k, []):
        dt = "boolean" if t == "bool" else "string"
        colx.append(f"""      <column caption={quoteattr(cap)} datatype='{dt}' name='[{name}]' role='{role}' type='nominal'>
        <calculation class='tableau' formula={quoteattr(formula)} />
      </column>""")
    return f"""    <datasource caption={quoteattr(view)} inline='true' name='{ds_name(k)}' version='18.1'>
      <connection class='federated'>
        <named-connections>
          <named-connection caption='localhost' name='{conn}'>
            <connection application-intent='false' authentication='sspi' class='sqlserver' dbname='dw_pluie' multi-subnet-failover='false' odbc-native-protocol='yes' one-time-sql='' server='localhost' />
          </named-connection>
        </named-connections>
        <relation connection='{conn}' name='{view}' table='[dw].[{view}]' type='table' />
        <metadata-records>
{chr(10).join(recs)}
        </metadata-records>
      </connection>
      <aliases enabled='yes' />
{chr(10).join(colx)}
{ds_instances(k)}
      <layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />
{ds_style(k)}
      <object-graph>
        <objects>
          <object caption='{view}' id='{obj}'>
            <properties context=''>
              <relation connection='{conn}' name='{view}' table='[dw].[{view}]' type='table' />
            </properties>
          </object>
        </objects>
      </object-graph>
    </datasource>"""


def params_xml():
    def members(vals):
        return "\n".join(f"          <member value={quoteattr(chr(34) + v + chr(34))} />" for v in vals)
    return f"""    <datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>
      <aliases enabled='yes' />
      <column caption='Culture' datatype='string' name='[Param_culture]' param-domain-type='list' role='measure' type='nominal' value='&quot;Blé&quot;'>
        <calculation class='tableau' formula='&quot;Blé&quot;' />
        <members>
{members(CULTURES)}
        </members>
      </column>
      <column caption='Pays' datatype='string' name='[Param_pays]' param-domain-type='list' role='measure' type='nominal' value='&quot;Maroc&quot;'>
        <calculation class='tableau' formula='&quot;Maroc&quot;' />
        <members>
{members(PAYS)}
        </members>
      </column>
    </datasource>"""


# ---------------------------------------------------------------- feuilles
def ref(k, inst):
    return f"[{ds_name(k)}].[{inst}]"


def deps(k, used):
    """used = liste de (colonne, dérivation) ; dérivation in none/sum/avg/attr."""
    view, cols = VIEWS[k]
    meta = {c: (t, role, cap) for c, t, role, cap, fmt in cols}
    calcs = {n: (cap, f, role, t) for n, cap, f, role, t in CALCS.get(k, [])}
    out, seen = [], set()
    for col, der in used:
        if col not in seen:
            seen.add(col)
            if col in meta:
                t, role, cap = meta[col]
                lt = TYPES[t][1]
                typ = "nominal" if role == "dimension" and lt == "string" else ("ordinal" if role == "dimension" else "quantitative")
                out.append(f"            <column caption={quoteattr(cap)} datatype='{lt}' name='[{col}]' role='{role}' type='{typ}' />")
            else:
                cap, f, role, t = calcs[col]
                dt = "boolean" if t == "bool" else "string"
                out.append(f"""            <column caption={quoteattr(cap)} datatype='{dt}' name='[{col}]' role='{role}' type='nominal'>
              <calculation class='tableau' formula={quoteattr(f)} />
            </column>""")
    for col, der in used:
        dmap = {"none": ("None", "nk"), "sum": ("Sum", "qk"), "avg": ("Avg", "qk"), "attr": ("Attribute", "nk"), "noneq": ("None", "qk"), "noneo": ("None", "ok")}
        d, sfx = dmap[der]
        typ = {"nk": "nominal", "qk": "quantitative", "ok": "ordinal"}[sfx]
        out.append(f"            <column-instance column='[{col}]' derivation='{d}' name='[{inst(col, der)}]' pivot='key' type='{typ}' />")
    return "\n".join(out)


def inst(col, der):
    return {"none": f"none:{col}:nk", "sum": f"sum:{col}:qk", "avg": f"avg:{col}:qk", "attr": f"attr:{col}:nk",
            "noneq": f"none:{col}:qk", "noneo": f"none:{col}:ok"}[der]


def sheet_style(extra=""):
    return f"""        <style>
          <style-rule element='worksheet'>
            <format attr='font-family' value='{FONT}' />
            <format attr='color' value='{TEXTE}' />
            <format attr='display-field-labels' scope='cols' value='false' />
          </style-rule>
          <style-rule element='table'>
            <format attr='background-color' value='{CARTE}' />
          </style-rule>
          <style-rule element='gridline'>
            <format attr='line-visibility' value='off' />
          </style-rule>
          <style-rule element='zeroline'>
            <format attr='line-visibility' value='off' />
          </style-rule>
          <style-rule element='axis'>
            <format attr='font-size' value='10' />
            <format attr='color' value='{MUTED}' />
          </style-rule>
          <style-rule element='header'>
            <format attr='font-size' value='10' />
            <format attr='color' value='{MUTED}' />
          </style-rule>
          <style-rule element='worksheet'>
            <format attr='font-size' value='10' />
          </style-rule>
{extra}
        </style>"""


def palette(k, field_inst, mapping):
    maps = "\n".join(f"""            <map to='{c}'>
              <bucket>&quot;{escape(v)}&quot;</bucket>
            </map>""" for v, c in mapping.items())
    return f"""          <style-rule element='mark'>
            <encoding attr='color' field='{ref(k, field_inst)}' type='palette'>
{maps}
            </encoding>
          </style-rule>"""


def worksheet(name, k, used, rows, cols, mark, encodings="", pane_style="", filters="", table_style="", extra_ds="", clabel=""):
    ds_list = f"            <datasource caption={quoteattr(VIEWS[k][0])} name='{ds_name(k)}' />"
    if extra_ds:
        ds_list = ds_list + "\n            <datasource name='Parameters' />"
    return f"""    <worksheet name={quoteattr(name)}>
      <table>
        <view>
          <datasources>
{ds_list}
          </datasources>
          <datasource-dependencies datasource='{ds_name(k)}'>
{deps(k, used)}
          </datasource-dependencies>
{extra_ds}
{filters}
          <aggregation value='true' />
        </view>
{sheet_style(table_style)}
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='{mark}' />
            <encodings>
{encodings}
            </encodings>
{clabel}
            <style>
              <style-rule element='mark'>
{pane_style}
              </style-rule>
            </style>
          </pane>
        </panes>
        <rows>{rows}</rows>
        <cols>{cols}</cols>
      </table>
      <simple-id uuid='{gid()}' />
    </worksheet>"""


def nl(t):
    return t.replace(chr(10), "&#10;")


def label(runs):
    """runs = liste de (texte, taille, couleur, gras). Retourne <customized-label>."""
    out = []
    for txt, size, color, bold in runs:
        b = " bold='true'" if bold else ""
        f = FONT_B if bold else FONT
        out.append(f"<run fontcolor='{color}' fontname='{f}' fontsize='{fs(size)}'{b}>{nl(escape(txt))}</run>")
    return "              <customized-label>\n                <formatted-text>\n                  " + "\n                  ".join(out) + "\n                </formatted-text>\n              </customized-label>"


sheets = []

# --- D1 KPI : le grand chiffre
k = "choc"
sheets.append(worksheet(
    "D1 · Chiffre clé", k,
    [("chute_txt", "none"), ("avant_txt", "none"), ("apres_txt", "none")],
    "", "", "Text",
    encodings=f"""              <text column='{ref(k, inst('chute_txt', 'none'))}' />
              <text column='{ref(k, inst('avant_txt', 'none'))}' />
              <text column='{ref(k, inst('apres_txt', 'none'))}' />""",
    pane_style="""                <format attr='mark-labels-show' value='true' />
                <format attr='text-align' value='left' />
                <format attr='vertical-align' value='top' />""",
    clabel=label([
        ("BLÉ · MAROC · RÉCOLTE 2016\n", 11, MUTED, True),
        (f"<{ref(k, inst('chute_txt', 'none'))}>", 84, OCRE, True),
        ("\nen une seule campagne\n\n", 17, TEXTE, False),
        (f"<{ref(k, inst('avant_txt', 'none'))}>", 26, TEXTE, True),
        ("  2014/15 · normale\n", 12, MUTED, False),
        (f"<{ref(k, inst('apres_txt', 'none'))}>", 26, OCRE, True),
        ("  2015/16 · sèche\n\n", 12, MUTED, False),
        ("Les deux tiers de la récolte perdus\nen un an. Pluie de la campagne :\n33 % sous la moyenne du pays.", 12, MUTED, False),
    ]),
))

# --- D2 carte (structure reprise d'une carte faite dans Tableau)
k = "carte"
_map = worksheet(
    "D2 · Carte", k,
    [("iso3", "none"), ("pays", "attr"), ("volatilite_ble_pct", "sum"), ("variabilite_pct", "sum"), ("part_irriguee_pct", "sum")],
    f"[{ds_name(k)}].[Latitude (generated)]", f"[{ds_name(k)}].[Longitude (generated)]", "Automatic",
    encodings=f"""              <color column='{ref(k, inst('volatilite_ble_pct', 'sum'))}' />
              <lod column='{ref(k, inst('iso3', 'none'))}' />
              <geometry column='[{ds_name(k)}].[Geometry (generated)]' />
              <tooltip column='{ref(k, inst('pays', 'attr'))}' />
              <tooltip column='{ref(k, inst('variabilite_pct', 'sum'))}' />
              <tooltip column='{ref(k, inst('part_irriguee_pct', 'sum'))}' />""",
    table_style=f"""          <style-rule element='mark'>
            <encoding attr='color' field='{ref(k, inst('volatilite_ble_pct', 'sum'))}' type='custom-interpolated'>
              <color-palette custom='true' name='' type='ordered-diverging'>
                <color>{SARCELLE}</color>
                <color>#F3EFE7</color>
                <color>{OCRE}</color>
              </color-palette>
            </encoding>
          </style-rule>
          <style-rule element='map'>
            <format attr='washout' value='0.0' />
          </style-rule>""",
)
_map = _map.replace("          </datasources>", "          </datasources>" + chr(10) + "          <mapsources>" + chr(10) + "            <mapsource name='Tableau' />" + chr(10) + "          </mapsources>", 1)
_map = _map.replace("name='[iso3]' role='dimension' type='nominal' />", "name='[iso3]' role='dimension' semantic-role='[Country].[ISO3166_3]' type='nominal' />", 1)
sheets.append(_map)

# --- D2 classement
sheets.append(worksheet(
    "D2 · Classement", k,
    [("pays", "none"), ("volatilite_ble_pct", "sum"), ("Calc_groupe", "none")],
    ref(k, inst("pays", "none")), ref(k, inst("volatilite_ble_pct", "sum")), "Bar",
    encodings=f"""              <color column='{ref(k, inst('Calc_groupe', 'none'))}' />
              <text column='{ref(k, inst('volatilite_ble_pct', 'sum'))}' />""",
    pane_style="""                <format attr='mark-labels-show' value='true' />
                <format attr='mark-labels-cull' value='false' />""",
).replace("<aggregation value='true' />", f"""<sort class='computed' column='{ref(k, inst('pays', 'none'))}' direction='DESC' using='{ref(k, inst('volatilite_ble_pct', 'sum'))}' />
          <aggregation value='true' />"""))

# --- D3 nuage de points
k = "lot"
sheets.append(worksheet(
    "D3 · Le pourquoi", k,
    [("pays", "none"), ("variabilite_pct", "sum"), ("volatilite_pct", "sum"), ("part_irriguee_pct", "sum"), ("Calc_groupe", "none")],
    ref(k, inst("volatilite_pct", "sum")), ref(k, inst("variabilite_pct", "sum")), "Circle",
    encodings=f"""              <color column='{ref(k, inst('Calc_groupe', 'none'))}' />
              <size column='{ref(k, inst('part_irriguee_pct', 'sum'))}' />
              <text column='{ref(k, inst('pays', 'none'))}' />
              <lod column='{ref(k, inst('pays', 'none'))}' />""",
    pane_style="""                <format attr='mark-labels-show' value='true' />
                <format attr='mark-labels-cull' value='false' />
                <format attr='size' value='2.2' />""",
    clabel="            <trendline enable-confidence-bands='false' enable-instant-analytics='true' enabled='true' exclude-color='true' exclude-intercept='false' fit='linear' />",
))

# --- D4 production et prix (deux mesures en lignes, à passer en double axe dans Tableau)
k = "prod"
pfilters = f"""          <filter class='categorical' column='{ref(k, inst('Calc_fculture', 'none'))}'>
            <groupfilter function='member' level='[{inst('Calc_fculture', 'none')}]' member='true' user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate' />
          </filter>"""
pfilters2 = pfilters + f"""
          <filter class='categorical' column='{ref(k, inst('Calc_fpays', 'none'))}'>
            <groupfilter function='member' level='[{inst('Calc_fpays', 'none')}]' member='true' user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate' />
          </filter>"""
param_deps = """          <datasource-dependencies datasource='Parameters'>
            <column caption='Culture' datatype='string' name='[Param_culture]' param-domain-type='list' role='measure' type='nominal' value='&quot;Blé&quot;'>
              <calculation class='tableau' formula='&quot;Blé&quot;' />
            </column>
            <column caption='Pays' datatype='string' name='[Param_pays]' param-domain-type='list' role='measure' type='nominal' value='&quot;Maroc&quot;'>
              <calculation class='tableau' formula='&quot;Maroc&quot;' />
            </column>
          </datasource-dependencies>"""
_mn = f"[{ds_name(k)}].[:Measure Names]"
_d4 = worksheet(
    "D4 · Production et prix", k,
    [("annee", "noneo"), ("production_t", "sum"), ("prix_usd_t", "avg"), ("Calc_fculture", "none"), ("Calc_fpays", "none")],
    f"({ref(k, inst('production_t', 'sum'))} + {ref(k, inst('prix_usd_t', 'avg'))})", ref(k, inst("annee", "noneo")), "Automatic",
    filters=pfilters2, extra_ds=param_deps,
    table_style=f"""          <style-rule element='axis'>
            <encoding attr='space' class='0' field='{ref(k, inst('prix_usd_t', 'avg'))}' field-type='quantitative' fold='true' scope='rows' type='space' />
          </style-rule>""",
)
# double axe (structure reprise de Tableau) : barres = production, ligne = prix
_panes = f"""        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Automatic' />
            <encodings>
              <color column='{_mn}' />
            </encodings>
          </pane>
          <pane id='1' selection-relaxation-option='selection-relaxation-allow' y-axis-name='{ref(k, inst('production_t', 'sum'))}'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Bar' />
            <encodings>
              <color column='{_mn}' />
            </encodings>
          </pane>
          <pane id='2' selection-relaxation-option='selection-relaxation-allow' y-axis-name='{ref(k, inst('prix_usd_t', 'avg'))}'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Line' />
            <encodings>
              <color column='{_mn}' />
            </encodings>
            <style>
              <style-rule element='mark'>
                <format attr='size' value='1.6' />
              </style-rule>
            </style>
          </pane>
        </panes>"""
_d4 = re.sub(r"        <panes>.*?        </panes>", lambda m: _panes, _d4, count=1, flags=re.S)
sheets.append(_d4)
sheets.append(worksheet(
    "D4 · Carte de chaleur", k,
    [("pays", "none"), ("annee", "noneo"), ("rendement_kg_ha", "avg"), ("Calc_fculture", "none")],
    ref(k, inst("pays", "none")), ref(k, inst("annee", "noneo")), "Square",
    encodings=f"""              <color column='{ref(k, inst('rendement_kg_ha', 'avg'))}' />""",
    filters=pfilters, extra_ds=param_deps,
    table_style=f"""          <style-rule element='mark'>
            <encoding attr='color' field='{ref(k, inst('rendement_kg_ha', 'avg'))}' type='custom-interpolated'>
              <color-palette custom='true' name='' type='ordered-sequential'>
                <color>#F3EFE7</color>
                <color>{SARCELLE}</color>
              </color-palette>
            </encoding>
          </style-rule>""",
))

# --- D5 contrôle FAO ↔ ministère
k = "ctrl"
sheets.append(worksheet(
    "D5 · Contrôle croisé", k,
    [("culture", "none"), ("annee", "noneo"), ("statut", "none"), ("ecart_pct", "sum")],
    ref(k, inst("culture", "none")), ref(k, inst("annee", "noneo")), "Square",
    encodings=f"""              <color column='{ref(k, inst('statut', 'none'))}' />
              <text column='{ref(k, inst('ecart_pct', 'sum'))}' />""",
    pane_style="""                <format attr='mark-labels-show' value='true' />
                <format attr='size' value='2.3' />""",
))
k = "qual"
sheets.append(worksheet(
    "D5 · Codes qualité", k,
    [("libelle", "none"), ("part_pct", "sum")],
    ref(k, inst("libelle", "none")), ref(k, inst("part_pct", "sum")), "Bar",
    encodings=f"""              <text column='{ref(k, inst('part_pct', 'sum'))}' />""",
    pane_style=f"""                <format attr='mark-labels-show' value='true' />
                <format attr='mark-color' value='{SARCELLE}' />""",
).replace("<aggregation value='true' />", f"""<sort class='computed' column='{ref(k, inst('libelle', 'none'))}' direction='DESC' using='{ref(k, inst('part_pct', 'sum'))}' />
          <aggregation value='true' />"""))
k = "etl"
mn = f"[{ds_name(k)}].[:Measure Names]"
etl_meas = ["lignes_lues", "lignes_ecrites", "lignes_rejetees", "duree_s"]
etl_filter = f"""          <filter class='categorical' column='{mn}'>
            <groupfilter function='union' user:op='manual'>
""" + "\n".join(f"""              <groupfilter function='member' level='[:Measure Names]' member='&quot;{ref(k, inst(m, 'sum'))}&quot;' />""" for m in etl_meas) + """
            </groupfilter>
          </filter>"""
sheets.append(worksheet(
    "D5 · Dernière exécution", k,
    [("package_name", "none"), ("statut", "none")] + [(m, "sum") for m in etl_meas],
    f"({ref(k, inst('package_name', 'none'))} / {ref(k, inst('statut', 'none'))})", mn, "Text",
    encodings=f"""              <text column='[{ds_name(k)}].[Multiple Values]' />""",
    filters=etl_filter,
))

# ---------------------------------------------------------------- tableaux de bord
_zid = [100]


def zid():
    _zid[0] += 1
    return _zid[0]


def zstyle(bg=None, border=None, margin=0, padding=None):
    f = []
    if bg:
        f.append(f"<format attr='background-color' value='{bg}' />")
    if border:
        f.append(f"<format attr='border-color' value='{border}' />")
        f.append("<format attr='border-style' value='solid' />")
        f.append("<format attr='border-width' value='1' />")
    else:
        f.append("<format attr='border-style' value='none' />")
    f.append(f"<format attr='margin' value='{margin}' />")
    if padding is not None:
        f.append(f"<format attr='padding' value='{padding}' />")
    return "<zone-style>" + "".join(f) + "</zone-style>"


def zbox(x, y, w, h):
    return f"h='{u(h, H)}' w='{u(w, W)}' x='{u(x, W)}' y='{u(y, H)}'"


def z_sheet(name, x, y, w, h, bg=CARTE, border="#E7E2D8", padding=14):
    return f"<zone {zbox(x, y, w, h)} id='{zid()}' is-fixed='true' name={quoteattr(name)} show-title='false'>{zstyle(bg, border, 0, padding)}</zone>"


def z_text(runs, x, y, w, h, bg=None, padding=4):
    rs = "".join(
        f"<run fontcolor='{c}' fontname='{FONT_B if b else FONT}' fontsize='{fs(s)}'{' bold=' + chr(39) + 'true' + chr(39) if b else ''}>{nl(escape(t))}</run>"
        for t, s, c, b in runs)
    return f"<zone {zbox(x, y, w, h)} id='{zid()}' type-v2='text'><formatted-text>{rs}</formatted-text>{zstyle(bg, None, 0, padding)}</zone>"


def z_block(x, y, w, h, color):
    return f"<zone {zbox(x, y, w, h)} id='{zid()}' type-v2='empty'>{zstyle(color)}</zone>"


def z_param(param, x, y, w, h):
    return f"<zone {zbox(x, y, w, h)} id='{zid()}' mode='compact' param='[Parameters].[{param}]' type-v2='paramctrl'>{zstyle(CARTE, '#E7E2D8', 0, 4)}</zone>"


def header(num, title, subtitle, sub_w=1300):
    return [
        z_block(40, 34, 56, 5, OCRE),
        z_text([(f"D{num}", 12, OCRE, True), ("   LA LOTERIE DE LA PLUIE", 12, MUTED, True)], 40, 44, 700, 30),
        z_text([(title, 30, TEXTE, True)], 40, 72, 1200, 54),
        z_text([(subtitle, 14, MUTED, False)], 40, 124, sub_w, 40),
        z_text([(SOURCE, 9, GRIS, False)], 40, 868, 1520, 26),
    ]


def dashboard(name, zones):
    inner = "\n            ".join(zones)
    return f"""    <dashboard name={quoteattr(name)}>
      <style>
        <style-rule element='table'>
          <format attr='background-color' value='{FOND}' />
        </style-rule>
      </style>
      <size maxheight='{H}' maxwidth='{W}' minheight='{H}' minwidth='{W}' />
      <zones>
        <zone h='100000' id='{zid()}' type-v2='layout-basic' w='100000' x='0' y='0'>
          {zstyle(FOND)}
        </zone>
            {inner}
      </zones>
      <simple-id uuid='{gid()}' />
    </dashboard>"""


dash = []
DASH_NAMES = ["1 · Le choc", "2 · La carte", "3 · Le pourquoi", "4 · Explorer", "5 · Qualité des données"]
dash.append(dashboard("1 · Le choc", header(1, "Une récolte qui s'effondre en une saison",
                      "Production de blé du Maroc par campagne. En ocre, les campagnes classées sèches par l'entrepôt (pluie nettement sous la normale).") + [
    z_sheet("D1 · Chiffre clé", 40, 170, 440, 680, padding=26),
    z_sheet("D1 · Barres", 500, 170, 1060, 680),
]))
dash.append(dashboard("2 · La carte", header(2, "Le Maghreb joue sa récolte à pile ou face",
                      "Volatilité du blé : écart-type des variations annuelles de la récolte, 19 pays. Ocre = instable, sarcelle = stable.") + [
    z_sheet("D2 · Carte", 40, 170, 1080, 680, padding=6),
    z_sheet("D2 · Classement", 1140, 170, 420, 680),
]))
dash.append(dashboard("3 · Le pourquoi", header(3, "Plus la pluie varie, plus la récolte est une loterie",
                      "Chaque cercle est un pays. Horizontal : variabilité de la pluie. Vertical : volatilité du blé. Taille : part des terres irriguées.") + [
    z_sheet("D3 · Le pourquoi", 40, 170, 1080, 680),
    z_text([("CORRÉLATION\n", 11, MUTED, True), ("r = 0,66\n", 44, OCRE, True),
            ("entre variabilité de la pluie et volatilité du blé (19 pays).\n\n", 13, TEXTE, False),
            ("La pluie seule explique\n", 11, MUTED, True), ("R² ≈ 0,44\n", 30, TEXTE, True),
            ("c'est la droite de tendance du graphique (0,66²).\n\n", 12, MUTED, False),
            ("Pluie + irrigation\n", 11, MUTED, True), ("R² = 0,51\n", 30, SARCELLE, True),
            ("régression à deux variables (rapport, partie 7) : effet de l'irrigation non significatif (t = −1,5).\n\n", 12, MUTED, False),
            ("Lecture : le Maroc (18 % de terres équipées) est en haut à droite ; l'Égypte (99,5 % équipées, très peu de pluie) en bas.", 12, TEXTE, False)],
           1140, 170, 420, 680, bg=CARTE, padding=24),
]))
dash.append(dashboard("4 · Explorer", header(4, "Explorer une culture, un pays",
                      "Choisissez une culture et un pays : production (barres) et prix (ligne), puis les rendements des 19 pays.", sub_w=1000) + [
    z_param("Param_culture", 1060, 92, 240, 60),
    z_param("Param_pays", 1320, 92, 240, 60),
    z_sheet("D4 · Production et prix", 40, 170, 1520, 270),
    z_sheet("D4 · Carte de chaleur", 40, 456, 1520, 394),
]))
dash.append(dashboard("5 · Qualité des données", header(5, "Des chiffres qu'on peut vérifier",
                      "Contrôle croisé FAO ↔ ministère de l'Agriculture (Maroc), codes qualité FAO et dernière exécution de l'ETL SSIS.") + [
    z_text([("RAPPROCHEMENTS\n", 10, MUTED, True), ("120", 28, TEXTE, True), ("\n10 cultures × 12 campagnes", 11, MUTED, False)], 40, 166, 290, 136, bg=CARTE, padding=14),
    z_text([("IDENTIQUES\n", 10, MUTED, True), ("108", 28, SARCELLE, True), ("\nécart < 0,05 %", 11, MUTED, False)], 346, 166, 290, 136, bg=CARTE, padding=14),
    z_text([("ALERTES > 10 %\n", 10, MUTED, True), ("3", 28, OCRE, True), ("\nraisins 2011, 2012 · maïs 2012", 11, MUTED, False)], 652, 166, 290, 136, bg=CARTE, padding=14),
    z_text([("CHIFFRES OFFICIELS\n", 10, MUTED, True), ("90,5 %", 28, TEXTE, True), ("\ndes lignes FAO (code A)", 11, MUTED, False)], 958, 166, 290, 136, bg=CARTE, padding=14),
    z_text([("ETL\n", 10, MUTED, True), ("8 / 8", 28, SARCELLE, True), ("\npackages OK · 13 + 5 tests", 11, MUTED, False)], 1264, 166, 296, 136, bg=CARTE, padding=14),
    z_sheet("D5 · Contrôle croisé", 40, 318, 860, 532),
    z_sheet("D5 · Codes qualité", 916, 318, 644, 220),
    z_sheet("D5 · Dernière exécution", 916, 554, 644, 296),
]))


# ---------------------------------------------------------------- assemblage
base = BASE.read_text(encoding="utf-8")
# feuille de contrôle : nom parlant
base = base.replace("name='Hoja 1'", "name='Contrôle 2016'")
# feuille D1 : style de la feuille (fond blanc, sans quadrillage)
base = base.replace("""        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Automatic' />
            <encodings>
              <color column='[federated.1guijda0kpjcnn10q7ix201rtru6].[none:classe:nk]' />""",
                    sheet_style() + """
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Bar' />
            <encodings>
              <color column='[federated.1guijda0kpjcnn10q7ix201rtru6].[none:classe:nk]' />""", 1)
base = base.replace("<column caption='Production T' datatype='real' name='[production_t]' role='measure' type='quantitative' />",
                    "<column caption='Production de blé (t)' datatype='real' default-format='n#,##0' name='[production_t]' role='measure' type='quantitative' />")

new_ds = "\n".join(datasource_xml(k) for k in VIEWS)
base = base.replace("  <datasources>\n", "  <datasources>\n" + params_xml() + "\n", 1)
base = base.replace("  </datasources>", new_ds + "\n  </datasources>", 1)
base = base.replace("name='D1 Le choc'", "name='D1 · Barres'")
# la Story (5 points) a été montée dans Tableau puis copiée dans build/story.xml
STORY = (ROOT / "build" / "story.xml").read_text(encoding="utf-8").split("<!--WINDOW-->")[0].rstrip()
base = base.replace("  </worksheets>", "\n".join(sheets) + "\n  </worksheets>\n  <dashboards>\n" + "\n".join(dash) + "\n    " + STORY + "\n  </dashboards>", 1)
# fenêtres : on laisse Tableau les recréer, sauf celles déjà présentes
base = re.sub(r"\s*<thumbnails>.*?</thumbnails>", "", base, flags=re.S)
# fenêtres : chaque feuille remplit sa zone (« Vue entière »)
FIT = {"D5 · Dernière exécution": "fit-width"}
wins = []
for name in re.findall(r"<worksheet name=\"([^\"]+)\">", "\n".join(sheets)):
    wins.append(f"""    <window class='worksheet' name={quoteattr(name)}>
      <cards>
        <edge name='left'>
          <strip size='160'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'>
            <card type='columns' />
          </strip>
          <strip size='2147483647'>
            <card type='rows' />
          </strip>
          <strip size='30'>
            <card type='title' />
          </strip>
        </edge>
      </cards>
      <viewpoint>
        <zoom type='{FIT.get(name, "entire-view")}' />
      </viewpoint>
      <simple-id uuid='{gid()}' />
    </window>""")
# fenêtres des tableaux de bord : la règle d'ajustement de chaque feuille dans sa zone
for dname, dxml in zip(DASH_NAMES, dash):
    zs = re.findall(r"name=\"([^\"]+)\" show-title='false'", dxml)
    vps = chr(10).join(f"""        <viewpoint name={quoteattr(z)}>
          <zoom type='{FIT.get(z, "entire-view")}' />
        </viewpoint>""" for z in zs)
    wins.append(f"""    <window class='dashboard' name={quoteattr(dname)}>
      <viewpoints>
{vps}
      </viewpoints>
      <active id='-1' />
      <simple-id uuid='{gid()}' />
    </window>""")
base = base.replace("  </windows>", "\n".join(wins) + "\n  </windows>", 1)
# feuille D1 · Barres : vue entière aussi
base = base.replace("""    <window class='worksheet' maximized='true' name='D1 · Barres'>""", """    <window class='worksheet' maximized='true' name='D1 · Barres'>""", 1)
_i = base.index("<window class='worksheet' maximized='true' name='D1 · Barres'>")
_j = base.index("<viewpoint>", _i)
base = base[:_j] + "<viewpoint>\n        <zoom type='entire-view' />" + base[_j + len("<viewpoint>"):]
OUT.write_text(base, encoding="utf-8")
print("écrit", OUT, len(base), "octets,", len(sheets), "feuilles,", len(dash), "tableaux de bord")
