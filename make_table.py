"""Write the list of pairs for the WDS maintainers: candidates/vdp-pairs.txt and .csv.

  .venv\\Scripts\\python make_table.py

A pair is listed when it is "new" in data/shortlist.csv, has no pair catalogue in
data/deep_check.csv, is at least 2 arcsec wide, and the two radial velocities
(when Gaia has both) differ by less than 2.5 sigma.
"""
import csv
import glob
import math
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

COLS = ["source_id", "ra", "dec", "parallax", "parallax_error", "pmra", "pmdec",
        "phot_g_mean_mag", "radial_velocity", "radial_velocity_error", "astrometry_origin"]

short = {r["primary_id"] + r["secondary_id"]: r
         for r in csv.DictReader(open("data/shortlist.csv", newline="")) if r["verdict"] == "new"}
deep = {r["primary_id"] + r["secondary_id"]: r
        for r in csv.DictReader(open("data/deep_check.csv", newline="", encoding="utf-8"))}
keys = [k for k, r in short.items()
        if k in deep and deep[k]["deep_verdict"] == "in no pair catalogue" and float(r["sep_arcsec"]) >= 2]
ids = {int(short[k][c]) for k in keys for c in ("primary_id", "secondary_id")}
star = {}
for f in glob.glob("data/raw/*.parquet"):
    t = pq.read_table(f, columns=COLS)
    for d in t.filter(pc.is_in(t["source_id"], pa.array(list(ids)))).to_pylist():
        star[d["source_id"]] = d


def wds_name(ra, dec):
    h = ra / 15
    m = (h - int(h)) * 60
    d = abs(dec)
    return f"{int(h):02d}{int(m):02d}{int((m - int(m)) * 10)}{'+' if dec >= 0 else '-'}{int(d):02d}{int((d - int(d)) * 60):02d}"


def sexa(ra, dec):
    h = ra / 15; m = (h - int(h)) * 60; s = (m - int(m)) * 60
    d = abs(dec); dm = (d - int(d)) * 60; ds = (dm - int(dm)) * 60
    return f"{int(h):02d}{int(m):02d}{s:05.2f}{'+' if dec >= 0 else '-'}{int(d):02d}{int(dm):02d}{ds:04.1f}"


rows = []
for k in keys:
    r = short[k]
    a, b = star[int(r["primary_id"])], star[int(r["secondary_id"])]
    both_rv = a["radial_velocity"] is not None and b["radial_velocity"] is not None
    if both_rv:
        drv = abs(a["radial_velocity"] - b["radial_velocity"])
        erv = math.hypot(a["radial_velocity_error"], b["radial_velocity_error"])
        if drv > 2.5 * erv:
            continue
    rows.append((r, a, b, both_rv))
rows.sort(key=lambda x: x[1]["ra"])

rv = lambda s: "    -" if s["radial_velocity"] is None else f"{s['radial_velocity']:5.1f}"
head = ("No  WDS-style   Primary J2000 (ep 2017.5)  PA    Sep     G1    G2    Plx1   Plx2   "
        "pmRA1  pmDE1  pmRA2  pmDE2   RV1   RV2  Gaia DR4 primary     Gaia DR4 secondary   Note")
lines = [head, "-" * len(head)]
out_csv = [["no", "wds_style", "ra_deg", "dec_deg", "pa_deg", "sep_arcsec", "g1", "g2", "plx1_mas", "plx2_mas",
            "pmra1", "pmdec1", "pmra2", "pmdec2", "rv1_kms", "rv2_kms", "gaia_dr4_primary", "gaia_dr4_secondary", "note"]]
for n, (r, a, b, both_rv) in enumerate(rows, 1):
    note = []
    if not both_rv:
        note.append("RV for one star only")
    if "nss" in (a["astrometry_origin"] or "") or "nss" in (b["astrometry_origin"] or ""):
        note.append("one star has a Gaia NSS orbit")
    note = "; ".join(note)
    lines.append(f"{n:<3d} {wds_name(a['ra'], a['dec'])}  {sexa(a['ra'], a['dec'])}       "
                 f"{float(r['pa_deg']):5.1f} {float(r['sep_arcsec']):6.2f}  {a['phot_g_mean_mag']:5.2f} {b['phot_g_mean_mag']:5.2f}  "
                 f"{a['parallax']:6.3f} {b['parallax']:6.3f}  {a['pmra']:6.2f} {a['pmdec']:6.2f} {b['pmra']:6.2f} {b['pmdec']:6.2f}  "
                 f"{rv(a)} {rv(b)}  {a['source_id']:<20d} {b['source_id']:<20d} {note}")
    out_csv.append([n, wds_name(a["ra"], a["dec"]), f"{a['ra']:.6f}", f"{a['dec']:.6f}", r["pa_deg"], r["sep_arcsec"],
                    f"{a['phot_g_mean_mag']:.2f}", f"{b['phot_g_mean_mag']:.2f}", f"{a['parallax']:.3f}", f"{b['parallax']:.3f}",
                    f"{a['pmra']:.2f}", f"{a['pmdec']:.2f}", f"{b['pmra']:.2f}", f"{b['pmdec']:.2f}",
                    rv(a).strip(), rv(b).strip(), a["source_id"], b["source_id"], note])
lines += ["", "Positions, angles and separations are from Gaia DR4 at epoch 2017.5 (ICRS). PA in degrees, Sep in arcsec,",
          "G in mag, Plx in mas, proper motions in mas/yr, RV in km/s.",
          "Every pair: parallaxes agree within 3 sigma, the proper motion difference is below the limit for a bound",
          "orbit (El-Badry, Rix & Heintz 2021), projected separation below 20,000 au.",
          "Checked on 14 December 2026 against: WDS summary file, WDSS summary file, El-Badry et al. 2021,",
          "SIMBAD and the VizieR catalogues tagged Multiple_Stars or Proper_Motions."]
Path("candidates").mkdir(exist_ok=True)
Path("candidates/vdp-pairs.txt").write_text("\n".join(lines) + "\n", encoding="ascii")
with open("candidates/vdp-pairs.csv", "w", newline="") as f:
    csv.writer(f).writerows(out_csv)
print("\n".join(lines))
