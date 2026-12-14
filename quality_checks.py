"""Extra checks on the 11 pairs, for the paper.

  .venv\\Scripts\\python quality_checks.py

1. Recomputes position angle and separation with astropy, independent of find_pairs.py.
2. Chance pairs: the search repeated on 20 copies of the sky shifted in declination.
3. Gaia DR3 data of the same stars (VizieR I/355): would a search on DR3 have kept the pair?
4. Kinematics that double star papers use: proper motion ratio (Harshaw 2016), tangential
   velocity difference, smallest total mass for a bound orbit, angle between the two space
   velocity vectors (Nugent 2025), distance difference along the line of sight.
5. Figures: colour-magnitude diagram and the 2MASS test.

Writes candidates/quality-checks.csv, candidates/quality-summary.txt and candidates/img/fig-*.png.
"""
import csv
import glob
import json
import sys

import numpy as np
import pyarrow.parquet as pq
from astropy import units as u
from astropy.coordinates import SkyCoord

import find_pairs as fp
from deep_check import get

K = 4.740470          # km/s per (mas/yr / mas)
GM = 887.13           # G * solar mass in au (km/s)^2
rng = np.random.default_rng(1)
rows = sorted(csv.DictReader(open("candidates/vdp-pairs-evidence.csv", newline="")), key=lambda r: int(r["no"]))
summary = []


def say(*a):
    line = " ".join(str(x) for x in a)
    print(line)
    summary.append(line)


# ---------------------------------------------------------------- Gaia DR4 rows from the raw files
COLS = ["source_id", "ra", "dec", "ref_epoch", "parallax", "parallax_error", "parallax_over_error", "pmra",
        "pmra_error", "pmdec", "pmdec_error", "phot_g_mean_mag", "bp_rp", "ruwe", "radial_velocity",
        "radial_velocity_error", "astrometry_origin", "ipd_frac_multi_peak"]
t = None
for f in sorted(glob.glob("data/raw/*.parquet")):
    part = pq.read_table(f, columns=COLS).to_pandas()
    t = part if t is None else __import__("pandas").concat([t, part], ignore_index=True)
t = t.set_index("source_id")
sample = t[(t.parallax > 2) & (t.parallax_over_error > 10) & (t.phot_g_mean_mag < 15)]
say("sample from raw files:", len(sample), "stars. ref_epoch values:", sorted(set(t.ref_epoch.dropna().round(2)))[:3])

# ---------------------------------------------------------------- 1. independent PA and separation
worst = 0
for r in rows:
    a, b = t.loc[int(r["gaia_dr4_primary"])], t.loc[int(r["gaia_dr4_secondary"])]
    ca, cb = SkyCoord(a.ra * u.deg, a.dec * u.deg), SkyCoord(b.ra * u.deg, b.dec * u.deg)
    r["_pa"], r["_sep"] = ca.position_angle(cb).deg, ca.separation(cb).arcsec
    worst = max(worst, abs(r["_pa"] - float(r["pa_deg"])), abs(r["_sep"] - float(r["sep_arcsec"])) * 10)
    r["_a"], r["_b"] = a, b
say(f"1. astropy recompute of PA and separation: largest difference from the table {worst:.3f} (deg, or 0.1 arcsec)")

# ---------------------------------------------------------------- 2. chance pairs
ids, s = fp.load_stars("data/stars.csv")
i0, j0, th0 = fp.pairs(s)
shifts = [k * 0.25 * sgn for k in range(1, 11) for sgn in (1, -1)]
tot, wide2, bins = [], [], {"<1000": [], "1000-5000": [], "5000-20000": []}
for d in shifts:
    i, j, th = fp.pairs(s, dec_shift=d)
    au = th * 1000 / np.minimum(s["parallax"][i], s["parallax"][j])
    tot.append(len(i) / 2)                       # every chance pair is counted in both orders
    wide2.append((th >= 2).sum() / 2)
    bins["<1000"].append((au < 1000).sum() / 2)
    bins["1000-5000"].append(((au >= 1000) & (au < 5000)).sum() / 2)
    bins["5000-20000"].append((au >= 5000).sum() / 2)
au0 = th0 * 1000 / np.minimum(s["parallax"][i0], s["parallax"][j0])
say(f"2. real sky: {len(i0)} pairs. Shifted sky, mean of {len(shifts)} shifts: {np.mean(tot):.2f} chance pairs "
    f"(sd {np.std(tot):.2f})")
for k, v in bins.items():
    lo, hi = {"<1000": (0, 1000), "1000-5000": (1000, 5000), "5000-20000": (5000, 1e9)}[k]
    say(f"   projected separation {k} au: real {((au0 >= lo) & (au0 < hi)).sum()}, chance {np.mean(v):.2f}")
chance = {"all": float(np.mean(tot)), "sd": float(np.std(tot)), "n_shifts": len(shifts),
          **{k: float(np.mean(v)) for k, v in bins.items()},
          "real_bins": {k: int(((au0 >= lo) & (au0 < hi)).sum()) for k, (lo, hi) in
                        {"<1000": (0, 1000), "1000-5000": (1000, 5000), "5000-20000": (5000, 1e9)}.items()}}


# ---------------------------------------------------------------- 3. Gaia DR3
def dr3(star):
    import time
    for attempt in range(6):          # the mirror sometimes answers with an empty table
        text = get({"-source": "I/355/gaiadr3", "-c": f"{star.ra} {star.dec:+}", "-c.rs": 1.0, "-sort": "_r",
                    "-out": "Source,Plx,e_Plx,pmRA,e_pmRA,pmDE,e_pmDE,RUWE,Gmag"})
        for line in text.splitlines():
            c = [x.strip() for x in line.split("\t")]
            if len(c) >= 9 and c[0].isdigit() and c[1] and abs(float(c[8]) - star.phot_g_mean_mag) < 0.5:
                return dict(zip(["plx", "eplx", "pmra", "epmra", "pmdec", "epmdec", "ruwe", "g"], map(float, c[1:9])))
        time.sleep(3)
    return None


for r in rows:
    A, B = dr3(r["_a"]), dr3(r["_b"])
    r["_dr3"] = None
    if A and B:
        dplx = abs(A["plx"] - B["plx"]) / np.hypot(A["eplx"], B["eplx"])
        dmu = np.hypot(A["pmra"] - B["pmra"], A["pmdec"] - B["pmdec"])
        smu = np.sqrt(A["epmra"] ** 2 + B["epmra"] ** 2 + A["epmdec"] ** 2 + B["epmdec"] ** 2)
        sep = float(r["sep_arcsec"])
        lim_eb = 0.44 * A["plx"] ** 1.5 / np.sqrt(sep) + 2 * smu          # El-Badry et al. 2021 constant
        r["_dr3"] = dict(dplx_sigma=dplx, dmu=dmu, lim=lim_eb, pm_ok=dmu <= lim_eb, A=A, B=B)
    print("DR3 pair", r["no"], r["_dr3"] and {k: round(float(v), 3) for k, v in r["_dr3"].items() if k not in "AB"})

# ---------------------------------------------------------------- 4. kinematics from DR4
for r in rows:
    a, b = r["_a"], r["_b"]
    plx = (a.parallax + b.parallax) / 2
    dmu = np.hypot(a.pmra - b.pmra, a.pmdec - b.pmdec)
    smu = np.sqrt(a.pmra_error ** 2 + b.pmra_error ** 2 + a.pmdec_error ** 2 + b.pmdec_error ** 2)
    r["_rpm"] = dmu / max(np.hypot(a.pmra, a.pmdec), np.hypot(b.pmra, b.pmdec))   # larger of the two motions
    r["_dv"], r["_dv_err"] = K * dmu / plx, K * smu / plx
    s_au = float(r["sep_arcsec"]) * 1000 / plx
    r["_mmin"] = r["_dv"] ** 2 * s_au / (2 * GM)
    r["_vesc1"] = np.sqrt(2 * GM * 1.0 / s_au)                      # escape velocity for 1 solar mass in total
    da, db = 1000 / a.parallax, 1000 / b.parallax
    r["_dd"] = da - db
    r["_dd_err"] = np.hypot(1000 * a.parallax_error / a.parallax ** 2, 1000 * b.parallax_error / b.parallax ** 2)
    r["_ang"] = r["_ang_hi"] = None
    if not (np.isnan(a.radial_velocity) or np.isnan(b.radial_velocity)):
        n = 20000

        def vec(st):
            p = rng.normal(st.parallax, st.parallax_error, n)
            return np.stack([K * rng.normal(st.pmra, st.pmra_error, n) / p,
                             K * rng.normal(st.pmdec, st.pmdec_error, n) / p,
                             rng.normal(st.radial_velocity, st.radial_velocity_error, n)], axis=1)
        va, vb = vec(a), vec(b)
        ang = np.degrees(np.arccos(np.clip((va * vb).sum(1) / np.linalg.norm(va, axis=1) / np.linalg.norm(vb, axis=1), -1, 1)))
        v0a = np.array([K * a.pmra / a.parallax, K * a.pmdec / a.parallax, a.radial_velocity])
        v0b = np.array([K * b.pmra / b.parallax, K * b.pmdec / b.parallax, b.radial_velocity])
        r["_ang"] = float(np.degrees(np.arccos(v0a @ v0b / np.linalg.norm(v0a) / np.linalg.norm(v0b))))
        r["_ang_hi"] = float(np.percentile(ang, 84))
        r["_speed"] = float(np.linalg.norm(v0a))
    r["_MG"] = [st.phot_g_mean_mag + 5 * np.log10(st.parallax / 100) for st in (a, b)]

# ---------------------------------------------------------------- write the table
out = []
for r in rows:
    a, b, d = r["_a"], r["_b"], r["_dr3"]
    out.append({
        "no": r["no"], "pa_astropy": f"{r['_pa']:.2f}", "sep_astropy": f"{r['_sep']:.3f}",
        "ruwe_dr4_primary": f"{a.ruwe:.2f}", "ruwe_dr4_secondary": f"{b.ruwe:.2f}",
        "bp_rp_primary": f"{a.bp_rp:.3f}", "bp_rp_secondary": f"{b.bp_rp:.3f}",
        "abs_g_primary": f"{r['_MG'][0]:.2f}", "abs_g_secondary": f"{r['_MG'][1]:.2f}",
        "rpm": f"{r['_rpm']:.3f}", "dv_tan_kms": f"{r['_dv']:.3f}", "dv_tan_err_kms": f"{r['_dv_err']:.3f}",
        "vesc_1msun_kms": f"{r['_vesc1']:.3f}", "min_total_mass_msun": f"{r['_mmin']:.3f}",
        "space_velocity_angle_deg": "" if r["_ang"] is None else f"{r['_ang']:.2f}",
        "space_velocity_angle_84pct_deg": "" if r["_ang"] is None else f"{r['_ang_hi']:.2f}",
        "los_distance_diff_pc": f"{r['_dd']:.2f}", "los_distance_diff_err_pc": f"{r['_dd_err']:.2f}",
        "dr3_plx_primary": d and f"{d['A']['plx']:.4f}", "dr3_plx_err_primary": d and f"{d['A']['eplx']:.4f}",
        "dr3_plx_secondary": d and f"{d['B']['plx']:.4f}", "dr3_plx_err_secondary": d and f"{d['B']['eplx']:.4f}",
        "dr3_plx_diff_sigma": d and f"{d['dplx_sigma']:.1f}",
        "dr3_pm_diff_masyr": d and f"{d['dmu']:.3f}", "dr3_pm_limit_elbadry_masyr": d and f"{d['lim']:.3f}",
        "dr3_pm_test": d and ("pass" if d["pm_ok"] else "fail"),
    })
with open("candidates/quality-checks.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
json.dump(chance, open("candidates/quality-chance.json", "w"), indent=1)
for o in out:
    say(o["no"], "rPM", o["rpm"], "dv", o["dv_tan_kms"], "+-", o["dv_tan_err_kms"], "Mmin", o["min_total_mass_msun"],
        "angle", o["space_velocity_angle_deg"], "dd", o["los_distance_diff_pc"], "+-", o["los_distance_diff_err_pc"],
        "| DR3 dplx sigma", o["dr3_plx_diff_sigma"], "pm", o["dr3_pm_test"], "| ruwe4", o["ruwe_dr4_primary"],
        o["ruwe_dr4_secondary"], "MG", o["abs_g_primary"], o["abs_g_secondary"], "bprp", o["bp_rp_primary"], o["bp_rp_secondary"])
open("candidates/quality-summary.txt", "w", encoding="utf-8").write("\n".join(summary) + "\n")

# ---------------------------------------------------------------- 5. figures
if "--nofig" in sys.argv:
    sys.exit()
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
BLUE, ORANGE = "#257de0", "#f47230"

fig, ax = plt.subplots(figsize=(5.2, 5.6), dpi=200)
bg = sample.dropna(subset=["bp_rp"])
ax.scatter(bg.bp_rp, bg.phot_g_mean_mag + 5 * np.log10(bg.parallax / 100), s=1.5, c="#c8c8c8", lw=0, rasterized=True,
           label=f"Sample ({len(bg):,} stars)")
for r in rows:
    a, b = r["_a"], r["_b"]
    ax.plot([a.bp_rp, b.bp_rp], r["_MG"], c="#555555", lw=0.7, zorder=2)
    ax.scatter(a.bp_rp, r["_MG"][0], s=26, c=BLUE, edgecolor="white", lw=0.6, zorder=3, label="Primary" if r["no"] == "1" else None)
    ax.scatter(b.bp_rp, r["_MG"][1], s=26, c=ORANGE, edgecolor="white", lw=0.6, zorder=3, label="Secondary" if r["no"] == "1" else None)
    ax.annotate(r["no"], (b.bp_rp, r["_MG"][1]), xytext=(4, -3), textcoords="offset points", fontsize=8)
ax.set_xlim(0, 3.2)
ax.set_ylim(13, -1)
ax.set_xlabel("BP − RP (mag)")
ax.set_ylabel("Absolute G magnitude")
ax.legend(frameon=False, loc="upper right")
fig.tight_layout()
fig.savefig("candidates/img/fig-cmd.png")

fig, ax = plt.subplots(figsize=(5.6, 3.2), dpi=200)
tm = [r for r in rows if r["twomass_rel_shift_arcsec"]]
tm.sort(key=lambda r: float(r["twomass_shift_expected_if_optical_arcsec"]))
for y, r in enumerate(tm):
    m, e = float(r["twomass_rel_shift_arcsec"]), float(r["twomass_shift_expected_if_optical_arcsec"])
    ax.plot([m, e], [y, y], c="#bbbbbb", lw=1, zorder=1)
    ax.scatter(m, y, s=30, c=BLUE, zorder=3, label="Measured change" if y == 0 else None)
    ax.scatter(e, y, s=30, facecolor="white", edgecolor=ORANGE, lw=1.6, zorder=3, label="Expected if optical" if y == 0 else None)
ax.axvline(0.34, c="#555555", lw=0.8, ls="--")
ax.text(0.345, len(tm) - 0.4, "3 sigma of 2MASS", fontsize=8, color="#555555")
ax.set_yticks(range(len(tm)))
ax.set_yticklabels([f"Pair {r['no']}" for r in tm])
ax.set_xlabel("Change of the relative position between 2MASS and Gaia DR4 (arcsec)")
ax.set_xlim(0, 0.85)
ax.set_ylim(-0.6, len(tm) + 0.2)
ax.legend(frameon=False, loc="center right")
fig.tight_layout()
fig.savefig("candidates/img/fig-2mass.png")
print("figures saved")
