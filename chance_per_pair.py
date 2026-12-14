"""Chance of a false pair, per pair.

  .venv\\Scripts\\python chance_per_pair.py

For each reported pair: take the primary and count the stars in the whole sample that would
pass the same parallax and proper motion tests as the real secondary (with the pair's own
separation in the proper motion limit). Those are unrelated stars that happen to match.
The chance that one of them sits as close as the real secondary, or closer, is

    count * pi * separation^2 / area of the field

With a count of zero the 95% upper limit of a Poisson count (3) is used.
The area is the sum of the 0.25 degree cells that hold at least one sample star.
Writes candidates/chance-per-pair.csv.
"""
import csv
import glob

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

COLS = ["source_id", "ra", "dec", "parallax", "parallax_error", "parallax_over_error", "pmra", "pmra_error",
        "pmdec", "pmdec_error", "phot_g_mean_mag"]
t = pd.concat([pq.read_table(f, columns=COLS).to_pandas() for f in sorted(glob.glob("data/raw/*.parquet"))])
t = t[(t.parallax > 2) & (t.parallax_over_error > 10) & (t.phot_g_mean_mag < 15)].set_index("source_id")
CELL = 0.25
cells = set(zip(np.floor(t.ra * np.cos(np.radians(t.dec)) / CELL).astype(int), np.floor(t.dec / CELL).astype(int)))
area = len(cells) * CELL ** 2
print(f"{len(t)} stars, field area {area:.0f} square degrees")

rows = sorted(csv.DictReader(open("candidates/vdp-pairs-evidence.csv", newline="")), key=lambda r: int(r["no"]))
out = []
for r in rows:
    a, b = t.loc[int(r["gaia_dr4_primary"])], t.loc[int(r["gaia_dr4_secondary"])]
    sep = float(r["sep_arcsec"])
    o = t[t.index != a.name]
    dplx = np.abs(o.parallax - a.parallax) / np.hypot(o.parallax_error, a.parallax_error)
    dmu = np.hypot(o.pmra - a.pmra, o.pmdec - a.pmdec)
    smu = np.sqrt(o.pmra_error ** 2 + a.pmra_error ** 2 + o.pmdec_error ** 2 + a.pmdec_error ** 2)
    match = o[(dplx <= 3) & (dmu <= 0.21095 * np.minimum(o.parallax, a.parallax) ** 1.5 / np.sqrt(sep) + 2 * smu)]
    assert b.name in match.index, "the real secondary must pass its own test"
    n = len(match) - 1
    p = max(n, 3) * np.pi * (sep / 3600) ** 2 / area
    out.append({"no": r["no"], "sep_arcsec": r["sep_arcsec"], "matching_stars_in_field": n,
                "field_area_deg2": f"{area:.0f}", "upper_limit": "yes" if n == 0 else "no",
                "chance_probability": f"{p:.1e}", "one_in": f"{1 / p:.0f}"})
    print(out[-1])
with open("candidates/chance-per-pair.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
print("largest:", max(float(o["chance_probability"]) for o in out), "sum:", sum(float(o["chance_probability"]) for o in out))
