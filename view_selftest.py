"""Write data/selftest-view.html: a picture of the made-up stars and the planted pairs.

  python view_selftest.py

Uses the same made-up stars as "find_pairs.py selftest".
"""
import json
from pathlib import Path

import find_pairs as fp

PLANTED = 50
s = fp.make_fake(planted=PLANTED)
i, j, theta = fp.pairs(s)
found = {(min(a, b), max(a, b)) for a, b in zip(i, j)}

stars = [[round(float(s["ra"][k]), 4), round(float(s["dec"][k]), 4),
          round(float(s["phot_g_mean_mag"][k]), 1)] for k in range(len(s["ra"]))]
pairs = []
for k in range(PLANTED):
    a, b = 2 * k, 2 * k + 1
    sep = float(fp.np.hypot((s["ra"][b] - s["ra"][a]) * fp.np.cos(fp.np.radians(s["dec"][a])),
                            s["dec"][b] - s["dec"][a]) * 3600)
    pairs.append({
        "n": k + 1, "found": (a, b) in found, "sep": round(sep, 1),
        "dist": round(3261.56 / float(s["parallax"][a])),          # light years
        "stars": [{"ra": float(s["ra"][x]), "dec": float(s["dec"][x]),
                   "mag": round(float(s["phot_g_mean_mag"][x]), 1),
                   "pmra": round(float(s["pmra"][x]), 2), "pmdec": round(float(s["pmdec"][x]), 2),
                   "plx": round(float(s["parallax"][x]), 3)} for x in (a, b)],
    })

html = Path(__file__).with_name("view_template.html").read_text(encoding="utf-8")
html = html.replace("/*DATA*/", "const STARS=" + json.dumps(stars, separators=(",", ":"))
                    + ";const PAIRS=" + json.dumps(pairs, separators=(",", ":")) + ";")
out = Path(__file__).parent / "data" / "selftest-view.html"
out.parent.mkdir(exist_ok=True)
out.write_text(html, encoding="utf-8")
print("saved", out, f"({len(stars)} stars, {len(pairs)} planted pairs, {sum(p['found'] for p in pairs)} found)")
