"""Write candidates/vdp-pairs-evidence.csv: every number behind every claim, per pair.

  .venv\\Scripts\\python make_evidence.py

Reads the Gaia DR4 files in data/raw, candidates/vdp-pairs.csv, data/deep_check.csv
and candidates/second-epoch.csv. Recomputes each test, so the file can be checked
line by line against the Gaia archive.
"""
import csv
import glob
import math

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

COLS = ["source_id", "ra", "dec", "parallax", "parallax_error", "pmra", "pmra_error", "pmdec", "pmdec_error",
        "phot_g_mean_mag", "radial_velocity", "radial_velocity_error", "astrometry_origin"]
TOP = {"1", "2", "8"}

pairs = list(csv.DictReader(open("candidates/vdp-pairs.csv", newline="")))
deep = {r["primary_id"] + r["secondary_id"]: r
        for r in csv.DictReader(open("data/deep_check.csv", newline="", encoding="utf-8"))}
old = {r["no"]: r for r in csv.DictReader(open("candidates/second-epoch.csv", newline=""))}
ids = [int(p[k]) for p in pairs for k in ("gaia_dr4_primary", "gaia_dr4_secondary")]
star = {}
for f in glob.glob("data/raw/*.parquet"):
    t = pq.read_table(f, columns=COLS)
    for d in t.filter(pc.is_in(t["source_id"], pa.array(ids))).to_pylist():
        star[d["source_id"]] = d

head = ["no", "shown_in_mail", "wds_style_designation", "ra_primary_deg", "dec_primary_deg", "epoch",
        "pa_deg", "sep_arcsec", "projected_sep_au", "g_primary", "g_secondary",
        "plx_primary_mas", "plx_primary_err", "plx_secondary_mas", "plx_secondary_err", "plx_diff_sigma",
        "pmra_primary", "pmdec_primary", "pmra_secondary", "pmdec_secondary",
        "pm_diff_masyr", "pm_diff_limit_bound_orbit_masyr",
        "rv_primary_kms", "rv_primary_err", "rv_secondary_kms", "rv_secondary_err", "rv_diff_sigma",
        "astrometry_origin_primary", "astrometry_origin_secondary",
        "dr3_plx_primary_mas", "dr3_ruwe_primary", "dr3_plx_secondary_mas", "dr3_ruwe_secondary",
        "twomass_epoch", "twomass_sep_arcsec", "twomass_pa_deg", "twomass_rel_shift_arcsec",
        "twomass_shift_expected_if_optical_arcsec", "twomass_result",
        "gaia_dr4_primary", "gaia_dr4_secondary"]
f2 = lambda v, n=3: "" if v is None else f"{v:.{n}f}"
RESULT = {"gap unchanged: the stars moved together": "consistent_with_cpm",
          "survey too coarse to tell": "not_significant",
          "survey shows the two stars as one dot": "unresolved",
          "gap changed: look at this pair": "inconsistent"}


def dr3(text):
    """'plx 8.0134 ruwe 7.693' -> ('8.0134', '7.693'). No distance in DR3 -> ('', '')."""
    w = text.split()
    return (w[1], w[3]) if len(w) == 4 and w[0] == "plx" else ("", "")

rows = []
for p in pairs:
    a, b = star[int(p["gaia_dr4_primary"])], star[int(p["gaia_dr4_secondary"])]
    plx = (a["parallax"] + b["parallax"]) / 2
    sep = float(p["sep_arcsec"])
    dplx = abs(a["parallax"] - b["parallax"]) / math.hypot(a["parallax_error"], b["parallax_error"])
    dpm = math.hypot(a["pmra"] - b["pmra"], a["pmdec"] - b["pmdec"])
    limit = 0.21095 * min(a["parallax"], b["parallax"]) ** 1.5 / math.sqrt(sep)
    limit += 2 * math.sqrt(a["pmra_error"] ** 2 + b["pmra_error"] ** 2 + a["pmdec_error"] ** 2 + b["pmdec_error"] ** 2)
    both = a["radial_velocity"] is not None and b["radial_velocity"] is not None
    drv = (abs(a["radial_velocity"] - b["radial_velocity"])
           / math.hypot(a["radial_velocity_error"], b["radial_velocity_error"])) if both else None
    d = deep[p["gaia_dr4_primary"] + p["gaia_dr4_secondary"]]
    o = old[p["no"]]
    rows.append([p["no"], "yes" if p["no"] in TOP else "no", p["wds_style"], f"{a['ra']:.7f}", f"{a['dec']:.7f}",
                 "2017.5", p["pa_deg"], p["sep_arcsec"], f"{sep * 1000 / plx:.0f}",
                 f2(a["phot_g_mean_mag"], 2), f2(b["phot_g_mean_mag"], 2),
                 f2(a["parallax"], 4), f2(a["parallax_error"], 4), f2(b["parallax"], 4), f2(b["parallax_error"], 4),
                 f2(dplx, 1), f2(a["pmra"]), f2(a["pmdec"]), f2(b["pmra"]), f2(b["pmdec"]), f2(dpm), f2(limit),
                 f2(a["radial_velocity"], 2), f2(a["radial_velocity_error"], 2),
                 f2(b["radial_velocity"], 2), f2(b["radial_velocity_error"], 2), f2(drv, 1),
                 a["astrometry_origin"], b["astrometry_origin"], *dr3(d["dr3_primary"]), *dr3(d["dr3_secondary"]),
                 o["year"], o["sep_then"], o["pa_then"], o["shift_seen_arcsec"], o["shift_if_unrelated_arcsec"],
                 RESULT[o["verdict"]], p["gaia_dr4_primary"], p["gaia_dr4_secondary"]])
# Reported pairs: 2MASS must show both stars as separate sources, so every pair has a second
# epoch from another telescope. The others go to a follow-up file and get no number.
RESULT_COL = head.index("twomass_result")
rows.sort(key=lambda r: int(r[0]))
followup = [r for r in rows if r[RESULT_COL] == "unresolved"]
rows = [r for r in rows if r[RESULT_COL] != "unresolved"]
for n, r in enumerate(rows, 1):
    r[0] = str(n)
for r in followup:
    r[0], r[1] = "", "no"
rows.sort(key=lambda r: (r[1] != "yes", int(r[0])))
with open("candidates/vdp-pairs-evidence.csv", "w", newline="") as f:
    csv.writer(f).writerows([head] + rows)
with open("candidates/vdp-pairs-followup.csv", "w", newline="") as f:
    csv.writer(f).writerows([head] + followup)
N_PAIRS = len(rows)
README = """vdp-pairs-evidence.csv
======================
N_PAIRS common proper motion pairs from Gaia DR4, found 14 December 2026.
One row per pair. The 3 pairs shown in the mail come first.

Source data
  Gaia DR4 gaia_source, bulk files GaiaSource_0010, 0011, 0012 and 0013 (region in Taurus).
  Sample: parallax > 2 mas, parallax_over_error > 10, G < 15.

Selection of a pair (after El-Badry, Rix & Heintz 2021, MNRAS 506, 2269)
  separation >= 1 arcsec and projected separation <= 20,000 au
  parallax difference <= 3 sigma
  proper motion difference <= 0.21095 * plx^1.5 / sqrt(sep) + 2 sigma   [mas/yr, mas, arcsec]
  The constant 0.21095 is stricter than the 0.44 of that paper.
  The list here keeps pairs with separation >= 2 arcsec, a radial velocity difference
  below 2.5 sigma where Gaia has both, and two separate sources in 2MASS.
  Two pairs that 2MASS does not resolve are in vdp-pairs-followup.csv, same columns, no number.

Not found in (checked 14 December 2026)
  WDS summary file (match radius 10 arcsec), WDSS summary file (3 arcsec),
  El-Badry et al. 2021 catalogue (3 arcsec, both components), SIMBAD (3 arcsec),
  VizieR catalogues tagged Multiple_Stars or Proper_Motions (3 arcsec).

Columns
  no                         running number, ordered by right ascension
  shown_in_mail              yes for the 3 pairs listed in the mail
  wds_style_designation      hhmmm+ddmm from the primary's position
  ra_primary_deg, dec_primary_deg, epoch   Gaia DR4 position of the primary, ICRS, epoch 2017.5
  pa_deg, sep_arcsec         position angle and separation of the secondary, Gaia DR4, epoch 2017.5
  projected_sep_au           sep_arcsec * 1000 / mean parallax
  g_primary, g_secondary     Gaia G magnitudes
  plx_*_mas, plx_*_err       Gaia DR4 parallax and standard error
  plx_diff_sigma             |plx1 - plx2| / sqrt(err1^2 + err2^2)
  pmra_*, pmdec_*            Gaia DR4 proper motions, mas/yr
  pm_diff_masyr              length of the proper motion difference vector
  pm_diff_limit_bound_orbit_masyr   the limit from the selection above, including the 2 sigma term
  rv_*_kms, rv_*_err         Gaia DR4 radial velocity and error. Empty when Gaia has none
  rv_diff_sigma              |rv1 - rv2| / sqrt(err1^2 + err2^2)
  astrometry_origin_*        Gaia DR4 flag for the module that provided the astrometry
  dr3_plx_*_mas, dr3_ruwe_*  Gaia DR3 parallax and RUWE of the same star, for comparison
  twomass_epoch              mean date of the 2MASS observation of the two stars
  twomass_sep_arcsec, twomass_pa_deg   separation and position angle from the 2MASS positions
  twomass_rel_shift_arcsec   change of the relative position between 2MASS and Gaia DR4
  twomass_shift_expected_if_optical_arcsec   primary's proper motion * years between the epochs
  twomass_result             consistent_with_cpm: shift below half the expected optical shift and below
                             3 sigma (1 sigma = 0.11 arcsec for a relative position). not_significant: expected shift below 3 sigma.
                             unresolved: 2MASS has one source for the pair
  gaia_dr4_primary, gaia_dr4_secondary   Gaia DR4 source_id of each star

Contact: Vincent van der Plas
"""
open("candidates/vdp-pairs-readme.txt", "w", encoding="ascii").write(README.replace("N_PAIRS", str(N_PAIRS)))
for r in rows:
    print(",".join(str(x) for x in r))
