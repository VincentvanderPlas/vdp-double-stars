"""Numbers that answer the referee-style review of the paper. Run after make_evidence.py.

  .venv\\Scripts\\python referee_checks.py

Writes candidates/referee-checks.json:
  base rate of stars with an orbit solution in the sample and in each class of pairs,
  the proper motion limit with the error projected on the difference vector (El-Badry et al. 2021),
  constellation, formal errors of theta and rho, Teff, image flags, 3D velocity difference,
  and the pairs that the radial velocity cut removed.
"""
import csv
import glob
import json

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from astropy import units as u
from astropy.coordinates import SkyCoord, get_constellation

import find_pairs as fp

K, GM = 4.740470, 887.13
COLS = ["source_id", "ra", "dec", "ra_error", "dec_error", "parallax", "parallax_error", "parallax_over_error",
        "pmra", "pmra_error", "pmdec", "pmdec_error", "phot_g_mean_mag", "radial_velocity", "radial_velocity_error",
        "astrometry_origin", "teff", "ipd_frac_multi_peak", "ipd_gof_harmonic_amplitude"]
t = pd.concat([pq.read_table(f, columns=COLS).to_pandas() for f in sorted(glob.glob("data/raw/*.parquet"))])
t = t[(t.parallax > 2) & (t.parallax_over_error > 10) & (t.phot_g_mean_mag < 15)].set_index("source_id")
nss = t.astrometry_origin.astype(str).str.contains("nss")
out = {"sample": len(t), "sample_nss": int(nss.sum())}

# ---- base rates per class of pair
ids, s = fp.load_stars("data/stars.csv")
i, j, th = fp.pairs(s)
short = {(int(r["primary_id"]), int(r["secondary_id"])): r for r in csv.DictReader(open("data/shortlist.csv", newline=""))}
short.update({(b, a): r for (a, b), r in list(short.items())})
rep = {(int(r["gaia_dr4_primary"]), int(r["gaia_dr4_secondary"]))
       for r in csv.DictReader(open("candidates/vdp-pairs-evidence.csv", newline=""))}
rep |= {(b, a) for a, b in rep}
cls = {}
for a, b in zip(ids[i], ids[j]):
    a, b = int(a), int(b)
    has = bool(nss.get(a, False) or nss.get(b, False))
    v = short[(a, b)]["verdict"] if (a, b) in short else "in WDS"
    for name in ["all"] + [v] + (["reported"] if (a, b) in rep else []):
        c = cls.setdefault(name, [0, 0])
        c[0] += 1
        c[1] += has
out["pairs_with_orbit_star"] = {k: {"pairs": v[0], "with_orbit_star": int(v[1])} for k, v in cls.items()}

# ---- per reported pair
rows = sorted(csv.DictReader(open("candidates/vdp-pairs-evidence.csv", newline="")), key=lambda r: int(r["no"]))
per = {}
for r in rows:
    a, b = t.loc[int(r["gaia_dr4_primary"])], t.loc[int(r["gaia_dr4_secondary"])]
    sep = float(r["sep_arcsec"])
    dx, dy = a.pmra - b.pmra, a.pmdec - b.pmdec
    dmu = np.hypot(dx, dy)
    s_proj = np.sqrt(((a.pmra_error ** 2 + b.pmra_error ** 2) * dx ** 2 + (a.pmdec_error ** 2 + b.pmdec_error ** 2) * dy ** 2)) / dmu
    plx = min(a.parallax, b.parallax)
    bare = 0.21095 * plx ** 1.5 / np.sqrt(sep)
    eb = 0.44 * plx ** 1.5 / np.sqrt(sep)
    ca = SkyCoord(a.ra * u.deg, a.dec * u.deg)
    # formal errors of rho and theta from the position errors of both stars (mas)
    e_pos = np.sqrt((a.ra_error ** 2 + b.ra_error ** 2 + a.dec_error ** 2 + b.dec_error ** 2) / 2)
    d = {"constellation": get_constellation(ca), "dmu": dmu, "limit_bare": bare, "limit_projected_sigma": bare + 2 * s_proj,
         "limit_elbadry_projected_sigma": eb + 2 * s_proj, "rho_err_mas": e_pos,
         "theta_err_deg": float(np.degrees(e_pos / 1000 / sep)),
         "teff": [None if np.isnan(x.teff) else round(float(x.teff)) for x in (a, b)],
         "ipd_gof_harmonic_amplitude": [round(float(x.ipd_gof_harmonic_amplitude), 2) for x in (a, b)],
         "ipd_frac_multi_peak": [int(x.ipd_frac_multi_peak) for x in (a, b)]}
    if not (np.isnan(a.radial_velocity) or np.isnan(b.radial_velocity)):
        p = (a.parallax + b.parallax) / 2
        dv3 = np.sqrt((K * dmu / p) ** 2 + (a.radial_velocity - b.radial_velocity) ** 2)
        d["dv3d_kms"] = dv3
        d["drv_err_kms"] = float(np.hypot(a.radial_velocity_error, b.radial_velocity_error))
        d["vesc_2msun_kms"] = float(np.sqrt(2 * GM * 2 / (sep * 1000 / p)))
    per[r["no"]] = {k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in d.items()}
out["per_pair"] = per

# ---- pairs removed by the radial velocity cut
deep = {(int(r["primary_id"]), int(r["secondary_id"])): r for r in csv.DictReader(open("data/deep_check.csv", newline="", encoding="utf-8"))}
cut = []
for (a, b), r in deep.items():
    sh = short.get((a, b))
    if r["deep_verdict"] != "in no pair catalogue" or not sh or sh["verdict"] != "new" or float(r["sep_arcsec"]) < 2:
        continue
    A, B = t.loc[a], t.loc[b]
    if np.isnan(A.radial_velocity) or np.isnan(B.radial_velocity):
        continue
    sig = abs(A.radial_velocity - B.radial_velocity) / np.hypot(A.radial_velocity_error, B.radial_velocity_error)
    if sig >= 2.5:
        h = A.ra / 15
        cut.append({"primary": a, "secondary": b, "ra": round(float(A.ra), 5), "dec": round(float(A.dec), 5),
                    "sep_arcsec": r["sep_arcsec"],
                    "pa_deg": round(float(SkyCoord(A.ra * u.deg, A.dec * u.deg).position_angle(SkyCoord(B.ra * u.deg, B.dec * u.deg)).deg), 1),
                    "g": [round(float(A.phot_g_mean_mag), 2), round(float(B.phot_g_mean_mag), 2)],
                    "rv": [round(float(A.radial_velocity), 2), round(float(B.radial_velocity), 2)],
                    "rv_err": [round(float(A.radial_velocity_error), 2), round(float(B.radial_velocity_error), 2)],
                    "rv_diff_sigma": round(float(sig), 1),
                    "orbit_star": "A" if "nss" in str(A.astrometry_origin) else "B" if "nss" in str(B.astrometry_origin) else "none",
                    "simbad": sh["simbad_primary"]})
out["removed_by_rv_cut"] = cut
json.dump(out, open("candidates/referee-checks.json", "w"), indent=1)
print(json.dumps(out, indent=1))
