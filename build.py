#!/usr/bin/env python3
"""Stáhne data z ČHMÚ (open data) a vyrobí jednosouborovou aplikaci index.html.

Použití:  python build.py        (cache v ./cache, smaž ji pro čerstvá data)
Teplota: Průhonice (0-203-0-11201018001), sníh + srážky: Říčany (0-203-0-11201026001)
"""
import csv, io, json, re, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
CACHE = HERE / "cache"
CACHE.mkdir(exist_ok=True)
BASE = "https://opendata.chmi.cz/meteorology/climate"
HIST = f"{BASE}/historical_csv/data/daily"
RECENT = f"{BASE}/recent/data/daily"
TEMP_ST = "0-203-0-11201018001"   # Průhonice
SNOW_ST = "0-203-0-11201026001"   # Říčany
FILL_ST = "0-20000-0-11567"       # Praha-Kbely: doplní díru v Průhonicích (1962–2009)

# (sloupec, složka, stanice, element, vtype)
SERIES = [
    ("tmax", "temperature", TEMP_ST, "TMA", None),
    ("tmin", "temperature", TEMP_ST, "TMI", None),
    ("tavg", "temperature", TEMP_ST, "T", "AVG"),
    ("tmax_k", "temperature", FILL_ST, "TMA", None),
    ("tmin_k", "temperature", FILL_ST, "TMI", None),
    ("tavg_k", "temperature", FILL_ST, "T", "AVG"),
    ("snew", "snow", SNOW_ST, "SNO", None),
    ("sdepth", "snow", SNOW_ST, "SCE", None),
    ("swe", "snow", SNOW_ST, "SVH", None),
    ("rain", "precipitation", SNOW_ST, "SRA", None),
]

def get(url, name):
    f = CACHE / name
    if f.exists():
        return f.read_bytes()
    print("stahuji", url, file=sys.stderr)
    req = urllib.request.Request(url, headers={"User-Agent": "pocasi-ricany-build"})
    data = urllib.request.urlopen(req, timeout=120).read()
    f.write_bytes(data)
    return data

def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None

values = {}  # col -> {"YYYY-MM-DD": v}

def put(col, dt, v):
    if v is not None:
        values.setdefault(col, {})[dt[:10]] = v

# 1) historická CSV
for col, folder, st, el, vt in SERIES:
    raw = get(f"{HIST}/{folder}/dly-{st}-{el}.csv", f"h-{st}-{el}.csv").decode("utf-8")
    for r in csv.DictReader(io.StringIO(raw)):
        if r["ELEMENT"] != el or (vt and r["TIMEFUNC"] != vt):
            continue
        put(col, r["DT"], num(r["VALUE"]))

# 2) „recent“ JSON – posledních 12 měsíců, přepisuje historii
by_station = {}
for col, _, st, el, vt in SERIES:
    by_station.setdefault(st, {})[(el, vt)] = col
for mm in range(1, 13):
    # výpis složky se mění, proto bez cache
    listing = urllib.request.urlopen(f"{RECENT}/{mm:02d}/", timeout=60).read().decode("utf-8", "replace")
    for st, m in by_station.items():
        for fn in sorted(set(re.findall(rf"dly-{st}-\d{{6}}\.json", listing))):
            d = json.loads(get(f"{RECENT}/{mm:02d}/{fn}", f"r-{fn}"))
            for row in d["data"]["data"]["values"]:
                _, el, vtype, dt, val = row[:5]
                col = m.get((el, None)) or m.get((el, vtype))
                if col and (m.get((el, None)) or vtype == "AVG"):
                    put(col, dt, num(val))

# doplnění teploty z Kbel tam, kde Průhonice nemají nic
filled = set()
for base in ("tmax", "tmin", "tavg"):
    for dt, v in values.get(base + "_k", {}).items():
        if dt not in values.setdefault(base, {}):
            values[base][dt] = v
            filled.add(dt)
    values.pop(base + "_k", None)

cols = [c for c, _, _, _, _ in SERIES if not c.endswith("_k")]
years = sorted({int(k[:4]) for c in values.values() for k in c})
last = max(k for c in values.values() for k in c)

# MM-DD -> řádky [rok, tmax, tmin, tavg, snew, sdepth, swe, rain]
days = {}
for dt in sorted({k for c in values.values() for k in c}):
    y, md = int(dt[:4]), dt[5:]
    row = [y] + [values.get(c, {}).get(dt) for c in cols] + [1 if dt in filled else 0]
    days.setdefault(md, []).append(row)

payload = {
    "cols": cols + ["kbely"],
    "last": last,
    "built": __import__("datetime").date.today().isoformat(),
    "days": days,
}
js = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
tpl = (HERE / "template.html").read_text(encoding="utf-8")
(HERE / "index.html").write_text(tpl.replace("/*__DATA__*/null", js), encoding="utf-8")
(HERE / "data.json").write_text(js, encoding="utf-8")
print(f"OK: {len(years)} let ({years[0]}–{years[-1]}), poslední den {last}, {len(js)/1024:.0f} kB", file=sys.stderr)
