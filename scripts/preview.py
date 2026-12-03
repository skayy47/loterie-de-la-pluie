"""Extract the Mediterranean scope from the raw FAOSTAT + World Bank files into small CSVs.
Usage: python -I scripts/preview.py <project_dir>
"""
import csv, io, json, sys, zipfile, collections, math, statistics as st
from pathlib import Path

root = Path(sys.argv[1])
raw, out = root / "data" / "raw", root / "data" / "preview"
out.mkdir(parents=True, exist_ok=True)

COUNTRIES = {
    "Morocco": "MAR", "Algeria": "DZA", "Tunisia": "TUN", "Libya": "LBY", "Egypt": "EGY",
    "Spain": "ESP", "Portugal": "PRT", "France": "FRA", "Italy": "ITA", "Greece": "GRC",
    "Türkiye": "TUR", "Cyprus": "CYP", "Syrian Arab Republic": "SYR", "Lebanon": "LBN",
    "Israel": "ISR", "Jordan": "JOR", "Iraq": "IRQ", "Iran (Islamic Republic of)": "IRN",
    "Saudi Arabia": "SAU",
}
CROPS = {"Wheat", "Barley", "Maize (corn)", "Olives", "Oranges", "Tomatoes", "Potatoes",
         "Dates", "Almonds, in shell", "Grapes"}
Y0, Y1 = 2000, 2023


def norm(area):
    return "Türkiye" if area.startswith("T") and area.endswith("rkiye") else area


def read_zip(name):
    z = zipfile.ZipFile(raw / name)
    n = [x for x in z.namelist() if "All_Data" in x][0]
    for r in csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8", errors="replace")):
        r["Area"] = norm(r["Area"])
        yield r


def in_scope(r):
    return r["Area"] in COUNTRIES and Y0 <= int(r["Year"]) <= Y1 and r["Value"] != ""


def write(name, header, rows):
    with open(out / name, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    print(f"{name}: {len(rows)} rows")
    return rows


# 1. Production: area harvested, yield, production
prod = write("faostat_production.csv", ["country", "crop", "year", "element", "unit", "value", "flag"],
             [[r["Area"], r["Item"], r["Year"], r["Element"], r["Unit"], r["Value"], r["Flag"]]
              for r in read_zip("Production_Crops_Livestock_E_All_Data_(Normalized).zip")
              if in_scope(r) and r["Item"] in CROPS and r["Element"] in {"Area harvested", "Yield", "Production"}])

# 2. Prices: USD/tonne, annual
write("faostat_prices.csv", ["country", "crop", "year", "usd_per_tonne", "flag"],
      [[r["Area"], r["Item"], r["Year"], r["Value"], r["Flag"]]
       for r in read_zip("Prices_E_All_Data_(Normalized).zip")
       if in_scope(r) and r["Item"] in CROPS and r["Element"] == "Producer Price (USD/tonne)"
       and r["Months"] == "Annual value"])

# 3. Irrigation: share of cropland equipped for irrigation + cropland area
land = collections.defaultdict(dict)
for r in read_zip("Inputs_LandUse_E_All_Data_(Normalized).zip"):
    if not in_scope(r):
        continue
    key = (r["Area"], int(r["Year"]))
    if r["Item"] == "Cropland" and r["Element"] == "Area":
        land[key]["crop"] = r["Value"]
    elif r["Item"] == "Land area equipped for irrigation" and r["Element"] == "Area":
        land[key]["irr"] = r["Value"]
    elif r["Item"] == "Land area equipped for irrigation" and r["Element"] == "Share in Cropland":
        land[key]["share"] = r["Value"]
write("faostat_irrigation.csv", ["country", "year", "cropland_1000ha", "irrigation_equipped_1000ha", "irrigation_share_pct"],
      [[c, y, v.get("crop", ""), v.get("irr", ""), v.get("share", "")] for (c, y), v in sorted(land.items())])

# 4. Rainfall: monthly mm (kept) + crop season Sep(y-1)..Aug(y)
rain = json.load(open(raw / "worldbank_cckp_rainfall_med_1901-2023.json", encoding="utf-8"))["data"]
monthly, season = [], []
for c, iso in COUNTRIES.items():
    s = collections.defaultdict(list)
    for ym, v in rain[iso].items():
        y, m = map(int, ym.split("-"))
        sy = y + 1 if m >= 9 else y
        s[sy].append(v)
        if Y0 - 1 <= y <= Y1:
            monthly.append([c, y, m, sy, v])
    for y in range(Y0, Y1 + 1):
        if len(s[y]) == 12:
            season.append([c, y, round(sum(s[y]), 1)])
write("rainfall_monthly.csv", ["country", "year", "month", "season_end_year", "rain_mm"], monthly)
write("rainfall_by_season.csv", ["country", "season_end_year", "rain_mm_sep_aug"], season)

# Checks
present = {(r[0], r[1]) for r in prod}
print("missing country/crop pairs:", sorted({(c, k) for c in COUNTRIES for k in CROPS} - present))
print("flags:", collections.Counter(r[6] for r in prod).most_common())

# Headline: wheat volatility vs rain variability + irrigation
wheat = collections.defaultdict(dict)
for r in prod:
    if r[1] == "Wheat" and r[3] == "Production":
        wheat[r[0]][int(r[2])] = float(r[5])
rs = collections.defaultdict(list)
for c, y, mm in season:
    rs[c].append(mm)
sh = collections.defaultdict(list)
for (c, y), v in land.items():
    if v.get("share"):
        sh[c].append(float(v["share"]))
rows = []
for c in COUNTRIES:
    v = [wheat[c][y] for y in sorted(wheat[c])]
    vol = st.pstdev([math.log(v[i] / v[i - 1]) for i in range(1, len(v))]) * 100
    rows.append([c, round(st.mean(sh[c]), 1), round(st.pstdev(rs[c]) / st.mean(rs[c]) * 100, 1), round(vol, 1)])
rows.sort(key=lambda r: -r[3])
write("headline_wheat_volatility.csv", ["country", "irrigation_share_pct", "rain_variability_pct", "wheat_volatility_pct"], rows)
for r in rows:
    print(r)
