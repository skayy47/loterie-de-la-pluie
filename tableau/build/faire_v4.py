# v3 -> v4 : D2 (titre, carte avec le Maroc entier) et légendes de la Story ; le classement D2 reste en direct.
from pathlib import Path
import re, subprocess, sys
import xml.dom.minidom as X
B = Path(__file__).resolve().parent; T = B.parent; ROOT = T.parent
# 1) carte au format de la zone (1080 x 680), sans titre ni pied
src = (ROOT / "rapport-final" / "geo" / "carte_d2.py").read_text(encoding="utf8")
src = src.replace("Path(__file__).resolve().parent", f"Path(r'{ROOT / 'rapport-final' / 'geo'}')")
src = src.replace("figsize=(11, 6.2), dpi=170", "figsize=(10.8, 6.8), dpi=200")
src = re.sub(r"ax\.set_title\(.*?\n", "\n", src); src = re.sub(r"fig\.text\(.*?fontsize=7, color=\"#6B7280\"\)", "", src, flags=re.S)
src = src.replace('"30_carte_D2_maroc.png"', '"31_carte_D2_tableau.png"').replace('fig.savefig(out, bbox_inches="tight", facecolor=BG)', 'fig.subplots_adjust(0.01, 0.09, 0.99, 0.99); fig.savefig(out, facecolor=BG)')
(B / "carte_tableau.py").write_text(src, encoding="utf8")
print(subprocess.run([sys.executable, "-I", str(B / "carte_tableau.py")], capture_output=True, text=True))
img = ROOT / "rapport-illustre" / "captures" / "31_carte_D2_tableau.png"
dst = T / "carte_D2_maroc.png"; dst.write_bytes(img.read_bytes())
# 2) classeur
s = (T / "LoterieDeLaPluie_v3.twb").read_text(encoding="utf8")
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a); s = s.replace(a, b)
rep("Le Maghreb joue sa récolte à pile ou face", "Maroc : 2e récolte la plus instable sur 19")
rep("2 · La carte : le Maghreb, champion de l&apos;instabilité", "2 · La carte : le Maroc, 2e plus instable sur 19")
rep("3 · Le pourquoi : la pluie fait la loterie (r = 0,66)", "3 · Le pourquoi : pluie et récolte liées (r = 0,66)")
m = re.search(r"<zone h='75556' w='67500' x='2500' y='18889' id='114' is-fixed='true' name=\"D2 · Carte\" show-title='false'>", s); assert m
s = s.replace(m.group(0), f"<zone h='75556' w='67500' x='2500' y='18889' id='114' is-centered='1' is-scaled='1' param='{dst.as_posix()}' type-v2='bitmap'>")
rep("Volatilité du blé : écart-type des variations annuelles de la récolte, 19 pays. Ocre = instable, sarcelle = stable.", "Volatilité du blé : écart-type des variations annuelles, 19 pays. Carte fixe, classement en direct.")
s, n1 = re.subn(r"\s*<worksheet name=['\"]D2 · Carte['\"].*?</worksheet>", "", s, flags=re.S)
s, n2 = re.subn(r"\s*<window [^>]*name=['\"]D2 · Carte['\"][^>]*>.*?</window>", "", s, flags=re.S)
s, n3 = re.subn(r"\s*<viewpoint name=['\"]D2 · Carte['\"](?: />|>.*?</viewpoint>)", "", s, flags=re.S)
print(n1, n2, n3, s.count("D2 · Carte"))
X.parseString(s.encode("utf8"))
(T / "LoterieDeLaPluie_v4.twb").write_text(s, encoding="utf8", newline=""); print("v4 OK")
