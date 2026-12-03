# Carte D2 refaite : volatilité du blé (19 pays), Maroc représenté avec son Sahara (sans frontière interne).
# Fond : Natural Earth 1:50m (domaine public). Valeurs : soutenance/build/facts.json (issues de dw.v_loterie).
import json, math, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.cm import ScalarMappable

HERE = Path(r'C:\Users\Usuario\Desktop\PROJECTS\5-SCHOOL-ISGA\isga-bi-project-dataset\rapport-final\geo')
ROOT = HERE.parents[1]
geo = json.loads((HERE / "ne_50m.geojson").read_text(encoding="utf8"))
facts = json.loads((ROOT / "soutenance" / "build" / "facts.json").read_text(encoding="utf8"))
vol = {p["iso3"]: p for p in facts["pays"]}
CODE = {"SAH": "MAR", "CYN": "CYP", "CNM": "CYP"}  # le Sahara est rattaché au Maroc

cmap = LinearSegmentedColormap.from_list("lp", ["#0E7490", "#7FB8C4", "#EDE6DA", "#E8A27C", "#C2410C"])
norm = Normalize(0, 85)
BG, LAND, EDGE = "#FFFFFF", "#ECEAE6", "#FFFFFF"

def rings(g):
    if g["type"] == "Polygon":
        return [g["coordinates"][0]]
    return [poly[0] for poly in g["coordinates"]]

fig, ax = plt.subplots(figsize=(10.8, 6.8), dpi=200)
fig.patch.set_facecolor(BG)
ax.set_facecolor("#DCEBF0")
ax.set_xlim(-19, 63); ax.set_ylim(12, 52)
ax.set_aspect(1 / math.cos(math.radians(33)))
ax.set_xticks([]); ax.set_yticks([])
for sp in ax.spines.values(): sp.set_visible(False)

moroc = []
for f in geo["features"]:
    a3 = f["properties"]["ADM0_A3"]
    iso = CODE.get(a3, f["properties"].get("ISO_A3_EH") or a3)
    if a3 == "MAR": iso = "MAR"
    col = cmap(norm(vol[iso]["volatilite"])) if iso in vol else LAND
    for r in rings(f["geometry"]):
        poly = Polygon(r, closed=True, facecolor=col, edgecolor=EDGE, linewidth=0.7, zorder=2)
        ax.add_patch(poly)
        if iso == "MAR": moroc.append(r)
# recouvrir la ligne Maroc / Sahara : même couleur, sans contour, par-dessus
cm = cmap(norm(vol["MAR"]["volatilite"]))
for r in moroc:
    ax.add_patch(Polygon(r, closed=True, facecolor=cm, edgecolor=cm, linewidth=0.3, zorder=3))
# contour extérieur du Maroc, tracé à part (on ne trace que les segments non partagés)
segs = {}
for r in moroc:
    for i in range(len(r) - 1):
        a, b = tuple(round(v, 4) for v in r[i]), tuple(round(v, 4) for v in r[i + 1])
        k = tuple(sorted([a, b])); segs[k] = segs.get(k, 0) + 1
for (a, b), n in segs.items():
    if n == 1: ax.plot([a[0], b[0]], [a[1], b[1]], color="#7C2D12", linewidth=0.9, zorder=4)

LAB = {"MAR": (-6.9, 32.0), "DZA": (2.5, 27.5), "TUN": (9.4, 33.6), "LBY": (17.5, 26.8), "EGY": (29.5, 26.3), "ESP": (-3.7, 40.0),
       "PRT": (-12.6, 39.6), "FRA": (2.4, 46.6), "ITA": (12.3, 42.6), "GRC": (22.2, 39.4), "CYP": (29.4, 35.4), "TUR": (34.5, 39.2),
       "SYR": (38.6, 35.1), "LBN": (32.3, 33.7), "ISR": (32.2, 31.4), "JOR": (36.8, 30.7), "IRQ": (43.6, 33.0), "IRN": (54.0, 32.5),
       "SAU": (44.8, 23.8)}
for iso, (x, y) in LAB.items():
    p = vol[iso]; strong = iso == "MAR"
    ax.text(x, y, f"{p['pays']}\n{p['volatilite']:.1f}".replace(".", ","), ha="center", va="center", zorder=6,
            fontsize=8.6 if strong else 7.4, fontweight="bold" if strong else "normal",
            color="#111827", linespacing=1.05,
            bbox=dict(boxstyle="round,pad=0.18", fc=(1, 1, 1, 0.72), ec="none"))

sm = ScalarMappable(norm=norm, cmap=cmap)
cb = fig.colorbar(sm, ax=ax, orientation="horizontal", fraction=0.045, pad=0.02, aspect=45)
cb.set_label("Volatilité du blé (%) : sarcelle = récolte stable, ocre = récolte instable", fontsize=9)
cb.ax.tick_params(labelsize=8)


out = ROOT / "rapport-illustre" / "captures" / "31_carte_D2_tableau.png"
fig.subplots_adjust(0.01, 0.09, 0.99, 0.99); fig.savefig(out, facecolor=BG)
print(out)
