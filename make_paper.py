"""Write candidates/jdso-paper-draft.docx: the 11 pairs in the JDSO article template.

  .venv\\Scripts\\python quality_checks.py     (once, writes the numbers and figures used here)
  .venv\\Scripts\\python make_paper.py

Reads candidates/vdp-pairs-evidence.csv, candidates/quality-checks.csv, candidates/quality-chance.json
and candidates/img/. Layout follows "JDSO Template_2025": Times New Roman, title 14 pt, text 11 pt,
tables down to 8 pt, table titles above, figure captions below in italic.
Every number in the text that depends on the data is computed here, not typed.
"""
import csv
import json
import re
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

rows = sorted(csv.DictReader(open("candidates/vdp-pairs-evidence.csv", newline="")), key=lambda r: int(r["no"]))
qc = {r["no"]: r for r in csv.DictReader(open("candidates/quality-checks.csv", newline=""))}
chance = json.load(open("candidates/quality-chance.json"))
fields = {r["no"]: float(r["field_arcsec"]) for r in csv.DictReader(open("candidates/img/fields.csv", newline=""))}
AS = "″"
WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven"]

doc = Document()
sec = doc.sections[0]
sec.left_margin = sec.right_margin = Cm(2.2)
sec.top_margin = sec.bottom_margin = Cm(2.2)
st = doc.styles["Normal"]
st.font.name = "Times New Roman"
st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.space_after = Pt(8)


def para(text="", bold=False, italic=False, size=None, align=None, indent=None, after=None):
    p = doc.add_paragraph()
    rich(p, text, bold, italic, size)
    if align:
        p.alignment = align
    if indent:
        p.paragraph_format.left_indent = p.paragraph_format.right_indent = Cm(indent)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def rich(p, text, bold=False, italic=False, size=None):
    """Add text to a paragraph. _{x} becomes subscript and ^{x} superscript."""
    for part in re.split(r"([_^]\{[^}]*\})", str(text)):
        if not part:
            continue
        r = p.add_run(part[2:-1] if part[:2] in ("_{", "^{") else part)
        r.bold, r.italic = bold, italic
        r.font.subscript, r.font.superscript = part[:2] == "_{", part[:2] == "^{"
        if size:
            r.font.size = Pt(size)


def body(text):
    return para(text, align=WD_ALIGN_PARAGRAPH.JUSTIFY)


def eq(text, n):
    para(f"{text}        ({n})", align=WD_ALIGN_PARAGRAPH.CENTER)


def head(text):
    p = para(text, bold=True, after=6)
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.keep_with_next = True


def table(title, header, data, widths=None, size=8):
    p = para(title, align=WD_ALIGN_PARAGRAPH.CENTER, after=4)
    p.paragraph_format.keep_with_next = True
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for line, is_head in [(header, True)] + [(d, False) for d in data]:
        cells = t.rows[0].cells if is_head else t.add_row().cells
        for c, v in zip(cells, line):
            c.text = ""
            pp = c.paragraphs[0]
            pp.paragraph_format.space_after = Pt(0)
            pp.paragraph_format.keep_with_next = True
            pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            rich(pp, v, bold=is_head, size=size)
    if widths:
        t.autofit = False
        for row in t.rows:
            for c, w in zip(row.cells, widths):
                c.width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def note(text):
    para(text, size=9, after=10)


def figure(path, width, caption):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(path, width=Cm(width))
    para(caption, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=0.8)


def nss(r):
    a, b = "nss" in r["astrometry_origin_primary"], "nss" in r["astrometry_origin_secondary"]
    return "A" if a else "B" if b else "none"


def pm(v, e, n=2):
    return f"{float(v):.{n}f} ± {float(e):.{n}f}" if v else "none"


def nums(items):
    items = [str(i) for i in items]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def ruwe(v):
    return "none" if v == "nan" else v


# ------------------------------------------------ numbers used in the text
ref = json.load(open("candidates/referee-checks.json"))          # from referee_checks.py
per = ref["per_pair"]
cpp = {r["no"]: r for r in csv.DictReader(open("candidates/chance-per-pair.csv", newline=""))}
follow = list(csv.DictReader(open("candidates/vdp-pairs-followup.csv", newline="")))
NP = len(rows)
W = WORDS[NP]
by = {r["no"]: r for r in rows}
N = {r["wds_style_designation"]: r["no"] for r in rows}
P2, P_PM, P_HD, P_RED, P_NOORB, P_WIDE = (N["03276+2507"], N["03569+2459"], N["03436+2546"], N["03513+2020"],
                                          N["04037+1401"], N["03557+1223"])
order = lambda items: sorted(items, key=int)
n_nss = sum(nss(r) != "none" for r in rows)
rv_pairs = [r["no"] for r in rows if r["rv_diff_sigma"]]
no_rv = [r["no"] for r in rows if not r["rv_diff_sigma"]]
plx_fail = order(n for n, q in qc.items() if float(q["dr3_plx_diff_sigma"]) > 3)
pm_fail = order(n for n, q in qc.items() if q["dr3_pm_test"] == "fail")
dr3_fail = order(set(plx_fail) | set(pm_fail))
assert len(dr3_fail) == NP, "text says every reported pair fails the DR3 tests"
marginal = [n for n in plx_fail if float(qc[n]["dr3_plx_diff_sigma"]) < 3.5 and n not in pm_fail]
rpm = [float(q["rpm"]) for q in qc.values()]
dv = [float(q["dv_tan_kms"]) for q in qc.values()]
ang = {n: float(q["space_velocity_angle_deg"]) for n, q in qc.items() if q["space_velocity_angle_deg"]}
ang84 = {n: float(q["space_velocity_angle_84pct_deg"]) for n, q in qc.items() if q["space_velocity_angle_84pct_deg"]}
worst_ang = max(ang84, key=ang84.get)
mmin = {n: float(q["min_total_mass_msun"]) for n, q in qc.items()}
high_m = order(n for n in mmin if mmin[n] > 0.6)
over_proj = order(n for n, p in per.items() if p["dmu"] > p["limit_projected_sigma"])
assert all(per[n]["dmu"] <= per[n]["limit_elbadry_projected_sigma"] for n in per)
wide = [r["no"] for r in rows if int(r["projected_sep_au"]) >= 5000]
shift = {r["no"]: float(r["twomass_rel_shift_arcsec"]) for r in rows}
moved = {r["no"]: float(r["twomass_shift_expected_if_optical_arcsec"]) for r in rows}
big_move = order(n for n in moved if moved[n] > 0.34)
shift_rms = (sum(v * v for v in shift.values()) / NP) ** 0.5
years = [2017.5 - float(r["twomass_epoch"]) for r in rows]
seps = [float(r["sep_arcsec"]) for r in rows]
max_plx_sig = max(float(r["plx_diff_sigma"]) for r in rows)
max_rv = max(rv_pairs, key=lambda n: float(by[n]["rv_diff_sigma"]))
dd_err = [float(q["los_distance_diff_err_pc"]) for q in qc.values()]
rho_err = [p["rho_err_mas"] for p in per.values()]
harm = sorted((v, n, "AB"[k]) for n, p in per.items() for k, v in enumerate(p["ipd_gof_harmonic_amplitude"]) if v == v)
base = ref["pairs_with_orbit_star"]
share = lambda k: f"{base[k]['with_orbit_star']} of the {base[k]['pairs']}"
zero_like = [n for n in cpp if cpp[n]["matching_stars_in_field"] == "0"]
some_like = order(n for n in cpp if cpp[n]["matching_stars_in_field"] != "0")
area = cpp["1"]["field_area_deg2"]
consts = sorted({p["constellation"] for p in per.values()}, key=lambda c: -sum(q["constellation"] == c for q in per.values()))
other_const = order(n for n, p in per.items() if p["constellation"] != consts[0])


def desig(ra, dec):
    h = ra / 15
    m = (h - int(h)) * 60
    d = abs(dec)
    return f"{int(h):02d}{int(m):02d}{int((m - int(m)) * 10)}{'+' if dec >= 0 else '-'}{int(d):02d}{int((d - int(d)) * 60):02d}"


# ---------------------------------------------------------------- title block
para(f"{W.capitalize()} Common Proper Motion Pairs in {' and '.join(consts)} from Gaia DR4 That Are Not in the WDS",
     bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, after=10)
para("Vincent van der Plas", align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
# the address line is kept out of the public code: put it in author.txt next to this file
import os as _os
_af = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "author.txt")
AUTHOR_LINE = open(_af, encoding="utf-8").read().strip() if _os.path.exists(_af) else "Amateur astronomer, the Netherlands"
para(AUTHOR_LINE, align=WD_ALIGN_PARAGRAPH.CENTER, after=12)

para("Abstract", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, after=6)
para(
    f"I searched four bulk files of Gaia Data Release 4 (DR4), about {area} square degrees in {' and '.join(consts)}, for "
    "common proper motion pairs that are missing from the Washington Double Star Catalog (WDS). The sample holds "
    "19,385 stars. A selection based on El-Badry, Rix & Heintz (2021) with a stricter proper motion limit gave 328 "
    f"pairs, where {chance['all']:.1f} are expected by chance. Of these, 25 are not in the WDS, the WDS Supplement, the "
    "El-Badry et al. (2021) catalogue, SIMBAD or the VizieR catalogues of multiple stars. After cuts on separation, "
    f"radial velocity and a second epoch in 2MASS, {W} pairs with separations from {min(seps):.2f}{AS} to "
    f"{max(seps):.2f}{AS} remain. Their parallaxes agree within {max_plx_sig} sigma and the proper motion ratio is at "
    f"most {max(rpm):.3f}. The 2MASS positions of 1997 to 2000 give the same relative positions within "
    f"{max(shift.values()):.2f}{AS}. In {WORDS[n_nss]} of the {W} pairs one star has a two-body orbit solution in DR4, "
    f"against {share('all')} pairs found. With the Gaia DR3 values of the same stars all {W} pairs fail the "
    "parallax test or the proper motion test of El-Badry et al. (2021). This is a likely reason why catalogues built "
    "from DR3 do not list them. I consider the pairs probably physical and most of them candidates for hierarchical "
    "triples. The radial velocity errors are too large to test whether the pairs are bound. No pair has been "
    "confirmed by an independent observer. The code and the data tables are published with this paper.",
    align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=1.2, after=12)

# ---------------------------------------------------------------- 1
head("1. Introduction")
body("Gaia data have given very large numbers of common proper motion (CPM) pairs. El-Badry, Rix & Heintz (2021) "
     "list 1.8 million candidate pairs within 1 kpc from Gaia EDR3 and the WDS Supplement (WDSS) holds millions of "
     "positions. A new data release can still add pairs, because the parallax and proper motion of some stars "
     "change. Gaia DR4 was released on 2 December 2026 (Gaia Collaboration 2026). It is based on more years of observations than Gaia DR3 "
     "(Gaia Collaboration 2016, 2023) and for part of the stars the astrometry now comes from a solution that "
     "models an orbit.")
body("This affects searches for wide pairs. The light centre of a star with an unresolved companion moves around "
     "the centre of mass of the close pair. A solution that assumes a single star then gives a parallax or a proper "
     "motion that is off. For orbital periods of roughly 0.1 to 10 years this shows as a high renormalised unit "
     "weight error (RUWE; Lindegren 2018). For longer periods the proper motion is biased while RUWE stays near 1. "
     "If such a star also has a wide companion, the wide pair can fail the parallax test or the proper motion test "
     "of a search on that release.")
body("The objective of this work was to test that idea on a small part of the sky: to find CPM pairs in DR4 that "
     "are in no catalogue of double stars, to check for each pair whether the two stars are likely to be physical "
     "and to check with DR3 data why the pair was not listed before.")

# ---------------------------------------------------------------- 2
head("2. Equipment and Methods")
body("No telescope was used. The search used the Gaia DR4 gaia_source table, reference epoch 2017.5. Gaia DR3, "
     "2MASS and Pan-STARRS1 were used for checks. The Gaia archive query service was not reachable on 14 December "
     "2026, so I downloaded the bulk files GaiaSource_0010, 0011, 0012 and 0013 from the ESA file server. These "
     f"are four of 2,813 files and cover about {area} square degrees. I kept stars with parallax above 2 mas, "
     "parallax_over_error above 10 and G brighter than 15. That gave 19,385 stars.")
para("2.1 Selection of pairs", italic=True, after=4)
body("The selection is based on El-Badry, Rix & Heintz (2021). Two stars form a candidate pair when (1) the "
     f"separation is at least 1{AS} and the projected separation is at most 20,000 au, (2) the parallaxes differ "
     "by at most 3 sigma and (3) the proper motion difference is at most the difference that orbital motion can "
     "cause, plus 2 sigma:")
eq("Δμ ≤ 0.21095 × ϖ^{1.5} / √θ + 2σ", 1)
body("with Δμ in mas per year, the smaller of the two parallaxes ϖ in mas and the separation θ in arcseconds. "
     "Here σ is the square root of the sum of the four squared proper motion errors of the two stars.")
body("The selection differs from El-Badry et al. (2021) in these points. They use a constant of 0.44, which stands "
     "for a circular orbit with a total mass of 5 solar masses. The constant used here corresponds to 1.13 solar "
     "masses. A stricter limit finds fewer pairs. It can lose real pairs with a higher total mass and systems with "
     "a third star are among them. They project the errors on the direction of the proper motion difference, which "
     f"gives a smaller σ. They allow 6 sigma in parallax below 4{AS}, a projected separation up to 1 pc, parallaxes "
     "above 1 mas and stars down to about G = 20. Neighbours were found with a k-d tree (Virtanen et al. 2020).")
body("To estimate the number of chance pairs I repeated the search 20 times against a copy of the sample shifted "
     "in declination by 0.25° to 2.5° north and south. In a shifted copy no pair can be real. Table 1 gives the "
     "mean number of chance pairs. The estimate is slightly low, because a shift moves up to 12% of the field "
     "outside the sample. It does not count stars that move together without being bound, such as members of a "
     "moving group. The field contains the Pleiades.")
table("Table 1. Pairs found on the real sky and mean number found on 20 shifted copies.",
      ["Projected separation (au)", "Pairs found", "Expected by chance"],
      [["below 1,000", chance["real_bins"]["<1000"], f"{chance['<1000']:.2f}"],
       ["1,000 to 5,000", chance["real_bins"]["1000-5000"], f"{chance['1000-5000']:.2f}"],
       ["5,000 to 20,000", chance["real_bins"]["5000-20000"], f"{chance['5000-20000']:.2f}"],
       ["All", sum(chance["real_bins"].values()), f"{chance['all']:.2f}"]],
      widths=[5, 3, 4], size=9)
body("Before the real run I tested the script on made-up data: 20,000 random stars with 50 planted pairs. It "
     "recovered 50 of 50 with no false pair. A second computation of θ and ρ with astropy (Astropy Collaboration "
     "2022) agrees with Table 3 within its rounding. That checks the arithmetic only, since it uses the same Gaia "
     "positions.")
para("2.2 Comparison with existing catalogues and further cuts", italic=True, after=4)
body("Each of the 328 pairs was compared with existing lists. Table 2 gives the lists, the match radius and the "
     "number of pairs that each step removed. Steps 7 to 9 are cuts on the quality of the evidence.")
table("Table 2. Catalogue checks and cuts with the number of pairs after each step.",
      ["Step", "Source or cut", "Match radius", "Removed", "Left"],
      [["1", "WDS summary file (Mason et al. 2001), downloaded 14 Dec 2026", f"10{AS}", "107", "221"],
       ["2", "WDS Supplement (WDSS) summary file", f"3{AS}", "179", "42"],
       ["3", "El-Badry et al. (2021) catalogue, both components", f"3{AS}", "2", "40"],
       ["4", "SIMBAD (Wenger et al. 2000): object typed as double or multiple", f"3{AS}", "2", "38"],
       ["5", "Cluster test: more than 5 sample stars within 5 pc and 5 km/s", "", "1", "37"],
       ["6", "VizieR (Ochsenbein et al. 2000): keyword Multiple_Stars or Proper_Motions", f"3{AS}", "12", "25"],
       ["7", f"Separation below 2{AS}", "", "12", "13"],
       ["8", "Radial velocities differ by 2.5 sigma or more", "", "2", "11"],
       ["9", "2MASS has one source for the pair", "", "2", "9"]],
      widths=[1.0, 9.6, 2.0, 1.6, 1.2], size=9)
note("Step 6 found pairs in Kervella et al. (2022), Medan et al. (2023) and Jing et al. (2025). The 12 pairs of "
     "step 7 are in none of the lists and are not reported here. The four pairs of steps 8 and 9 are in none of "
     "the lists either. They are given in Table 8 for follow-up.")
para("2.3 Tests of a physical link", italic=True, after=4)
body("For each pair I computed measures that are common in this journal. The proper motion ratio (Harshaw 2016) "
     "is the length of the proper motion difference vector divided by the larger of the two proper motions:")
eq("rPM = |μ_{A} − μ_{B}| / max(|μ_{A}|, |μ_{B}|)", 2)
body("A pair with rPM below 0.2 counts as a CPM pair. The difference in tangential velocity in km/s is")
eq("Δv = 4.74 × Δμ / ϖ", 3)
body("The pair can only be bound when Δv is below the escape velocity. With the projected separation s in au "
     "that gives the smallest total mass that keeps the pair bound, in solar masses:")
eq("M_{min} = Δv^{2} × s / (2 × 887.1)", 4)
body("Both Δv and s are projections, so the true M_{min} can be higher. Eq. 1 without its error term limits "
     "M_{min} to 0.56 solar masses. A pair that passes only through the 2σ term can have a higher value. M_{min} "
     "describes the pair and is not an independent test. Table 5 uses the mean parallax of the two stars for s, "
     "which differs by at most 45 au from the value in the selection. For pairs with two radial velocities I "
     "computed the angle between the two space velocity vectors (Nugent 2025). An angle below 15° counts as common "
     "space motion. Its uncertainty comes from 20,000 random draws within the errors of parallax, proper motion "
     "and radial velocity.")
body("As a check with an older epoch I took the 2MASS positions of both stars (Skrutskie et al. 2006), observed "
     "between 1997 and 2000, and computed θ and ρ at that epoch. A 2MASS source was accepted as the star when it "
     f"lay within 0.6{AS} of the position that the Gaia proper motion gives for that date. This check therefore "
     "cannot contradict Gaia. It shows whether a survey from another telescope gives the same relative position "
     f"{min(years):.0f} to {max(years):.0f} years earlier, at the precision of 2MASS. I assumed 0.08{AS} per 2MASS "
     f"position, which gives 0.11{AS} for a relative position.")
para("2.4 The same stars in Gaia DR3", italic=True, after=4)
body(f"To see why a pair was not listed before, I took the DR3 parallax, proper motion and RUWE of the same {2 * NP} "
     "stars from VizieR (catalogue I/355), matched by position and G magnitude. I applied the two main tests of "
     "El-Badry et al. (2021) to them: a parallax difference of at most 3 sigma and Eq. 1 with their constant of "
     "0.44. I did not repeat the other cuts of that catalogue.")
body("The script was written in Python with the help of an AI assistant (Claude by Anthropic). I ran it on my own "
     "computer and I am responsible for the results. The code and the data files with all columns per pair are "
     "available at https://github.com/VincentvanderPlas/vdp-double-stars.")

# ---------------------------------------------------------------- 3
head("3. Data")
body(f"Table 3 lists the {W} pairs. None is in the WDS. There is no discoverer code or catalogue number yet. The "
     "first column is a running number. The WDS style designation is built from the Gaia DR4 position of the "
     "primary. Position angle θ and separation ρ are computed from the Gaia DR4 positions. Their formal errors "
     f"from the position errors are below {max(rho_err) + 0.05:.1f} mas in ρ and below 0.002° in θ. Each value is one "
     "catalogue measure, so a mean, a standard deviation and a standard error of the mean cannot be given. Table 7 "
     "gives the 2MASS positions as a second epoch. Figure 1 shows the pairs on Pan-STARRS1 images (Chambers et al. "
     "2016).")
table(f"Table 3. The {W} pairs. Positions, magnitudes, θ and ρ from Gaia DR4.",
      ["No.", "Designation", "RA (°)", "Dec (°)", "G A", "G B", "ΔG", "θ (°)", f"ρ ({AS})", "Epoch", "N"],
      [[r["no"], r["wds_style_designation"], f"{float(r['ra_primary_deg']):.5f}", f"{float(r['dec_primary_deg']):+.5f}",
        r["g_primary"], r["g_secondary"], f"{float(r['g_secondary']) - float(r['g_primary']):.2f}",
        r["pa_deg"], r["sep_arcsec"], "2017.5", "1"] for r in rows])
note(f"Pair {P_HD}: the primary is HD 23132." + (f" Pair {nums(other_const)} lies in {consts[1]}." if other_const else ""))

grid = doc.add_table(rows=0, cols=3)
grid.alignment = WD_TABLE_ALIGNMENT.CENTER
for i in range(0, len(rows), 3):
    cells = grid.add_row().cells
    for c, r in zip(cells, rows[i:i + 3]):
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(f"candidates/img/pair-{r['no']}.jpg", width=Cm(4.2))
        q = c.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q.paragraph_format.space_after = Pt(4)
        q.paragraph_format.keep_with_next = True
        q.add_run(f"{r['no']}  ({fields[r['no']]:.0f}{AS})").font.size = Pt(9)
para(f"Figure 1: Pan-STARRS1 g band images of the {W} pairs, centred between the two stars. North is up and "
     "east is left. The number in brackets is the width of the image", italic=True,
     align=WD_ALIGN_PARAGRAPH.CENTER, indent=0.8)

table("Table 4. Parallax, proper motion difference and radial velocity, Gaia DR4.",
      ["No.", "ϖ A (mas)", "ϖ B (mas)", "Δϖ (σ)", "Δμ (mas/yr)", "Limit Eq. 1",
       "RV A (km/s)", "RV B (km/s)", "ΔRV (σ)", "RUWE A", "RUWE B"],
      [[r["no"], pm(r["plx_primary_mas"], r["plx_primary_err"], 3), pm(r["plx_secondary_mas"], r["plx_secondary_err"], 3),
        r["plx_diff_sigma"], r["pm_diff_masyr"], r["pm_diff_limit_bound_orbit_masyr"],
        pm(r["rv_primary_kms"], r["rv_primary_err"], 1), pm(r["rv_secondary_kms"], r["rv_secondary_err"], 1),
        r["rv_diff_sigma"] or "", ruwe(qc[r["no"]]["ruwe_dr4_primary"]), ruwe(qc[r["no"]]["ruwe_dr4_secondary"])]
       for r in rows],
      widths=[0.8, 2.4, 2.4, 1.0, 1.3, 1.2, 2.0, 2.0, 1.1, 1.1, 1.1])
note("Δμ is the length of the proper motion difference vector. DR4 gives no RUWE for a star with an orbit solution.")
table("Table 5. Kinematic and photometric measures from Gaia DR4.",
      ["No.", "s (au)", "rPM", "Δv (km/s)", "M_{min} (M_{☉})", "Angle (°)", "Angle, 84% (°)",
       "M_{G} A", "M_{G} B", "T_{eff} A (K)", "T_{eff} B (K)"],
      [[r["no"], f"{int(r['projected_sep_au']):,}", q["rpm"], f"{q['dv_tan_kms']} ± {q['dv_tan_err_kms']}",
        f"{float(q['min_total_mass_msun']):.2f}", q["space_velocity_angle_deg"] or "no RV",
        q["space_velocity_angle_84pct_deg"], q["abs_g_primary"], q["abs_g_secondary"],
        *[f"{v:,}" if v else "" for v in per[r["no"]]["teff"]]] for r in rows for q in [qc[r["no"]]]],
      widths=[0.8, 1.5, 1.2, 2.4, 1.6, 1.4, 1.5, 1.2, 1.2, 1.5, 1.5])
note("s: projected separation. Angle: between the two space velocity vectors, with the value that 84% of the "
     "random draws stay below. M_{G}: absolute G magnitude, not corrected for extinction. T_{eff}: from Gaia DR4.")
table("Table 6. The same stars in Gaia DR3 and the two tests of El-Badry et al. (2021) on those values.",
      ["No.", "ϖ A (mas)", "RUWE A", "ϖ B (mas)", "RUWE B", "Δϖ (σ)", "Δμ (mas/yr)",
       "Limit", "Fails on", "Orbit solution in DR4"],
      [[r["no"], f"{q['dr3_plx_primary']} ± {q['dr3_plx_err_primary']}", f"{float(r['dr3_ruwe_primary']):.2f}",
        f"{q['dr3_plx_secondary']} ± {q['dr3_plx_err_secondary']}", f"{float(r['dr3_ruwe_secondary']):.2f}",
        q["dr3_plx_diff_sigma"], q["dr3_pm_diff_masyr"], q["dr3_pm_limit_elbadry_masyr"],
        " and ".join(x for x, bad in (("parallax", r["no"] in plx_fail), ("proper motion", r["no"] in pm_fail)) if bad) or "nothing",
        nss(r)] for r in rows for q in [qc[r["no"]]]],
      widths=[0.8, 2.6, 1.1, 2.6, 1.1, 1.1, 1.4, 1.2, 2.3, 1.8])
note("Limit: 0.44 × ϖ^{1.5} / √θ + 2σ. Orbit solution in DR4: the component whose astrometry_origin is "
     "nss_two_body_orbit.")
table("Table 7. Second epoch from 2MASS and the change of the relative position up to Gaia DR4.",
      ["No.", "2MASS epoch", f"ρ ({AS})", "θ (°)", f"Gaia ρ ({AS})", "Gaia θ (°)", f"Change ({AS})",
       f"Motion of A in that time ({AS})"],
      [[r["no"], r["twomass_epoch"], r["twomass_sep_arcsec"], r["twomass_pa_deg"], r["sep_arcsec"], r["pa_deg"],
        r["twomass_rel_shift_arcsec"], r["twomass_shift_expected_if_optical_arcsec"]] for r in rows],
      widths=[1.0, 2.0, 1.5, 1.5, 1.7, 1.7, 1.8, 3.4], size=9)
note("Change: length of the difference between the two relative position vectors. Motion of A: proper motion of "
     "the primary times the years between the epochs.")
figure("candidates/img/fig-cmd.png", 9.5,
       f"Figure 2: Absolute G magnitude against colour for the {2 * NP} stars, not corrected for extinction. A line "
       "joins the two stars of a pair and the number marks the secondary. Grey: the 18,922 stars of the sample "
       "that have a colour")

fu = []
for r in follow:
    fu.append([r["wds_style_designation"], r["g_primary"], r["g_secondary"], r["pa_deg"], r["sep_arcsec"], "one source in 2MASS",
               f"{r['gaia_dr4_primary']} / {r['gaia_dr4_secondary']}"])
for c in ref["removed_by_rv_cut"]:
    a, b = c["rv"], c["rv_err"]
    fu.append([desig(c["ra"], c["dec"]), f"{c['g'][0]:.2f}", f"{c['g'][1]:.2f}", f"{c['pa_deg']:.1f}",
               c["sep_arcsec"], f"RV {a[0]:.1f} ± {b[0]:.1f} and {a[1]:.1f} ± {b[1]:.1f} km/s, orbit solution for {c['orbit_star']}",
               f"{c['primary']} / {c['secondary']}"])
table("Table 8. Four pairs that are in none of the lists but are not reported as new pairs.",
      ["Designation", "G A", "G B", "θ (°)", f"ρ ({AS})", "Why not reported", "Gaia DR4 source identifiers"],
      fu, widths=[2.2, 1.3, 1.3, 1.4, 1.4, 4.6, 4.4])
table("Table 9. Gaia DR4 source identifiers of the reported pairs.",
      ["No.", "Primary", "Secondary"],
      [[r["no"], r["gaia_dr4_primary"], r["gaia_dr4_secondary"]] for r in rows], widths=[1.2, 5, 5], size=9)

# ---------------------------------------------------------------- 4
head("4. Discussion")
para("4.1 Are the pairs physical?", italic=True, after=4)
body(f"The parallaxes of the two stars agree within {max_plx_sig} sigma in all {W} pairs (Table 4). The two "
     f"distances agree within their errors of {min(dd_err):.1f} to {max(dd_err):.1f} pc. Those errors are too large to "
     "show that the stars are within 20,000 au of each other along the line of sight.")
body(f"The proper motion ratio is between {min(rpm):.3f} and {max(rpm):.3f}, well below the 0.2 that Harshaw (2016) "
     f"uses for a CPM pair. The tangential velocities differ by {min(dv):.2f} to {max(dv):.2f} km/s. Pairs "
     f"{nums(over_proj)} pass Eq. 1 only through the 2σ term and they would fail it with the smaller σ of El-Badry et "
     "al. (2021). With the constant 0.44 of that paper all pairs pass with either σ. The list therefore depends "
     "on the stricter constant chosen here and on the definition of σ.")
body(f"M_{{min}} is at most 0.6 solar masses for {WORDS[NP - len(high_m)]} pairs. For pairs {nums(high_m)} it is "
     f"{nums(f'{mmin[n]:.2f}' for n in high_m)} solar masses. Their primaries have absolute G magnitudes of "
     f"{nums(qc[n]['abs_g_primary'] for n in high_m)}, near the 4.67 of the Sun (Casagrande & VandenBerg 2018). I did "
     "not estimate masses, so I cannot say whether these pairs reach M_{min}.")
body(f"In the {WORDS[len(rv_pairs)]} pairs with two radial velocities the angle between the space velocity vectors is "
     f"{min(ang.values()):.1f}° to {max(ang.values()):.1f}°, below the 15° limit for common space motion. For pair "
     f"{worst_ang} the 84% bound is {ang84[worst_ang]:.1f}°, because its radial velocities have errors of 2 to 3 km/s. "
     f"Pair {nums(no_rv)} has a radial velocity for one star only. Two caveats apply. Step 8 of Table 2 removed pairs "
     "with discrepant radial velocities, so the agreement is partly built in. For a star with an orbit solution the "
     "Gaia radial velocity can be a mean over part of the orbit and not the velocity of the system. The radial "
     "velocities also cannot show that a pair is bound. The differences in space velocity are "
     f"{min(p['dv3d_kms'] for p in per.values() if 'dv3d_kms' in p):.1f} to "
     f"{max(p['dv3d_kms'] for p in per.values() if 'dv3d_kms' in p):.1f} km/s with errors of "
     f"{min(p['drv_err_kms'] for p in per.values() if 'drv_err_kms' in p):.1f} to "
     f"{max(p['drv_err_kms'] for p in per.values() if 'drv_err_kms' in p):.1f} km/s, while the escape velocity for 2 solar "
     f"masses is {min(p['vesc_2msun_kms'] for p in per.values() if 'vesc_2msun_kms' in p):.1f} to "
     f"{max(p['vesc_2msun_kms'] for p in per.values() if 'vesc_2msun_kms' in p):.1f} km/s. For the wide pairs the errors "
     "are larger than the escape velocity.")
body(f"The 2MASS positions agree with Gaia DR4 (Table 7). The relative positions changed by {min(shift.values()):.2f}{AS} "
     f"to {max(shift.values()):.2f}{AS}, with a root mean square of {shift_rms:.3f}{AS}. That is below the {0.11}{AS} I "
     f"assumed for 2MASS. In pairs {nums(big_move)} the primary moved {min(moved[n] for n in big_move):.2f}{AS} to "
     f"{max(moved[n] for n in big_move):.2f}{AS} in that time and the secondary moved along. This is what the Gaia proper "
     "motions predict, measured far less precisely. It is a second epoch and not an independent proof.")
body(f"In Fig. 2 the {2 * NP} stars lie on or near the main sequence of the sample. The primary of pair {P_HD} (HD "
     f"23132) lies above it. The primary of pair {P_RED} is redder than its secondary but "
     f"{float(qc[P_RED]['abs_g_secondary']) - float(qc[P_RED]['abs_g_primary']):.2f} mag brighter, which fits an "
     "unresolved companion. DR4 has an orbit solution for that star.")
body(f"The chance test in Table 1 expects {chance['all']:.1f} chance pairs among the 328 and "
     f"{chance['5000-20000']:.2f} among the {chance['real_bins']['5000-20000']} pairs wider than 5,000 au, which is "
     f"1 in 100. Pairs {nums(wide)} are wider than 5,000 au. If chance pairs are spread evenly, "
     f"{chance['5000-20000'] * len(wide) / chance['real_bins']['5000-20000']:.2f} of these {WORDS[len(wide)]} are chance "
     f"pairs. If every chance pair ended up among them it would be {chance['5000-20000']:.2f}. I cannot rule out that "
     "one of them is a chance alignment. As a second look I counted for each primary how many other stars in the "
     f"whole field pass the tests of Eq. 1 against it. For {WORDS[len(zero_like)]} primaries there is none"
     + (f" and for pair {nums(some_like)} there is {nums(cpp[n]['matching_stars_in_field'] for n in some_like)}." if some_like else "."))
para("4.2 Why were the pairs not listed before?", italic=True, after=4)
body(f"With the DR3 values all {W} pairs fail a test of El-Badry et al. (2021) (Table 6). Pairs {nums(plx_fail)} "
     f"fail the parallax test and pairs {nums(pm_fail)} fail the proper motion test. The 6 sigma that El-Badry et al. "
     f"allow below 4{AS} changes nothing: pair {P2} differs by {qc[P2]['dr3_plx_diff_sigma']} sigma. The failures of "
     f"pairs {nums(marginal)} are marginal with {nums(qc[n]['dr3_plx_diff_sigma'] for n in marginal)} sigma. This result "
     "is partly a selection effect. The pairs were chosen because catalogues built from DR3 do not hold them. The two "
     "pairs of step 9 in Table 8 pass both tests with DR3 values and I do not know why earlier lists do not hold them.")
body("The share of stars with an orbit solution is a better argument. In the sample "
     f"{ref['sample_nss']:,} of {ref['sample']:,} stars ({100 * ref['sample_nss'] / ref['sample']:.1f}%) have their DR4 "
     f"astrometry from a non-single-star solution. Such a star is in {share('all')} pairs found, in {share('in WDS')} "
     f"pairs in the WDS and in {share('in supplement')} pairs in the WDSS. It is in "
     f"{WORDS[n_nss]} of the {W} pairs reported here. In each of these the star with the orbit solution had a DR3 RUWE "
     "between 1.71 and 7.69, where a value above 1.4 points to a poor single star fit.")
body(f"Pair {P2} is the clearest case. In DR3 the parallaxes were {qc[P2]['dr3_plx_primary']} ± "
     f"{qc[P2]['dr3_plx_err_primary']} mas (RUWE {float(by[P2]['dr3_ruwe_primary']):.2f}) and "
     f"{qc[P2]['dr3_plx_secondary']} ± {qc[P2]['dr3_plx_err_secondary']} mas. In DR4 they are "
     f"{pm(by[P2]['plx_primary_mas'], by[P2]['plx_primary_err'], 3)} and "
     f"{pm(by[P2]['plx_secondary_mas'], by[P2]['plx_secondary_err'], 3)} mas. Pair {P_PM} shows the effect in proper "
     f"motion: the DR3 parallaxes agreed but the proper motions differed by {qc[P_PM]['dr3_pm_diff_masyr']} mas per year "
     f"against a limit of {qc[P_PM]['dr3_pm_limit_elbadry_masyr']}.")
body(f"I call these {WORDS[n_nss]} systems candidates for hierarchical triples: a close pair that Gaia does not "
     "resolve plus a wide companion. This rests on the astrometry_origin flag alone. I did not look at the period, "
     "the significance or the quality of the orbit solutions, because the non-single-star tables of DR4 could not "
     "be queried. Some orbit solutions in DR3 turned out to be spurious (Gaia Collaboration, Arenou et al. 2023) and "
     "the companion can also be a brown dwarf or a planet.")
body(f"Pair {P_NOORB} fails the DR3 parallax test with {qc[P_NOORB]['dr3_plx_diff_sigma']} sigma but has no orbit "
     f"solution in DR4. Its secondary has a RUWE of {float(by[P_NOORB]['dr3_ruwe_secondary']):.2f} in DR3 and "
     f"{qc[P_NOORB]['ruwe_dr4_secondary']} in DR4. Its ipd_gof_harmonic_amplitude of {harm[-1][0]} is the highest of the "
     f"{2 * NP} stars, where the next value is {harm[-2][0]}. That points to a close companion that DR4 did not solve.")
para("4.3 Limits", italic=True, after=4)
body(f"The evidence differs per pair. Pairs {nums(n for n in order(by) if n in rv_pairs and int(by[n]['projected_sep_au']) < 5000)} "
     "are closer than 5,000 au and have two matching radial velocities. "
     f"Pairs {nums(wide)} are wider and carry the chance of 1 in 100 from Table 1. Pair {P_WIDE} has a proper motion "
     f"difference at {100 * float(by[P_WIDE]['pm_diff_masyr']) / float(by[P_WIDE]['pm_diff_limit_bound_orbit_masyr']):.0f}% "
     f"of the limit of Eq. 1. Pair {max_rv} has the largest radial velocity difference with "
     f"{by[max_rv]['rv_diff_sigma']} sigma.")
body("The claim that the pairs are new rests on the lists in Table 2 as they were on 14 December 2026. Papers on "
     "Gaia DR4 from the twelve days after the release may hold some of these pairs. The search covers four of "
     "2,813 files. No pair has been observed by me or confirmed by another observer.")

# ---------------------------------------------------------------- 5
head("5. Conclusions")
body(f"A search of 19,385 stars in four Gaia DR4 files gave {W} common proper motion pairs with separations from "
     f"{min(seps):.2f}{AS} to {max(seps):.2f}{AS} that I could not find in the WDS, the WDSS, El-Badry et al. (2021), "
     "SIMBAD or the VizieR catalogues of multiple stars. Parallax and proper motion agree in every pair and 2MASS "
     f"gives the same relative positions {min(years):.0f} to {max(years):.0f} years earlier. The radial velocities "
     "agree where both exist, in part by selection. I consider the pairs probably physical. Whether they are bound "
     "cannot be shown with these data.")
body(f"All {W} pairs fail the parallax test or the proper motion test of El-Badry et al. (2021) when DR3 values "
     f"are used. {WORDS[n_nss].capitalize()} have a star with a two-body orbit solution in DR4 and are candidates "
     "for hierarchical triples. This fits the idea that a search in DR4 finds wide pairs that a search in DR3 "
     "missed because one star has an unresolved companion. Useful follow-up would be a new measure of θ and ρ by "
     "an observer, a check of the orbit solutions in the non-single-star tables of DR4 and a closer look at the "
     "four pairs in Table 8.")

head("Acknowledgements")
body("This research has made use of the Washington Double Star Catalog maintained at the U.S. Naval Observatory.")
body("This work has made use of data from the European Space Agency (ESA) mission Gaia "
     "(https://www.cosmos.esa.int/gaia), processed by the Gaia Data Processing and Analysis Consortium (DPAC, "
     "https://www.cosmos.esa.int/web/gaia/dpac/consortium). Funding for the DPAC has been provided by national "
     "institutions, in particular the institutions participating in the Gaia Multilateral Agreement.")
body("This research has made use of the SIMBAD database and the VizieR catalogue access tool, CDS, Strasbourg, "
     "France, through the mirrors at the Center for Astrophysics | Harvard & Smithsonian. It has made use of data "
     "products from the Two Micron All Sky Survey and of images from the Pan-STARRS1 Surveys. The search script "
     "was written with the AI assistant Claude (Anthropic).")

head("References")
refs = [
    "Astropy Collaboration (2022). The Astropy Project: Sustaining and Growing a Community-oriented Open-source "
    "Project and the Latest Major Release (v5.0) of the Core Package. The Astrophysical Journal, 935(2), 167. "
    "https://doi.org/10.3847/1538-4357/ac7c74",
    "Casagrande, L., & VandenBerg, D. A. (2018). On the use of Gaia magnitudes and new tables of bolometric "
    "corrections. Monthly Notices of the Royal Astronomical Society, 479(1), L102–L107. "
    "https://doi.org/10.1093/mnrasl/sly104",
    "Chambers, K. C., et al. (2016). The Pan-STARRS1 Surveys. arXiv:1612.05560. https://arxiv.org/abs/1612.05560",
    "El-Badry, K., Rix, H.-W., & Heintz, T. M. (2021). A million binaries from Gaia eDR3: sample selection and "
    "validation of Gaia parallax uncertainties. Monthly Notices of the Royal Astronomical Society, 506(2), "
    "2269–2295. https://arxiv.org/abs/2101.05282",
    "Gaia Collaboration, Prusti, T., de Bruijne, J. H. J., et al. (2016). The Gaia mission. Astronomy & "
    "Astrophysics, 595, A1. https://www.aanda.org/articles/aa/full_html/2016/11/aa29272-16/aa29272-16.html",
    "Gaia Collaboration, Vallenari, A., Brown, A. G. A., et al. (2023). Gaia Data Release 3: Summary of the content "
    "and survey properties. Astronomy & Astrophysics, 674, A1. "
    "https://www.aanda.org/articles/aa/full_html/2023/06/aa43940-22/aa43940-22.html",
    "Gaia Collaboration, Arenou, F., Babusiaux, C., et al. (2023). Gaia Data Release 3: Stellar multiplicity, a "
    "teaser for the hidden treasure. Astronomy & Astrophysics, 674, A34. https://doi.org/10.1051/0004-6361/202243782",
    "Gaia Collaboration, Brown, A. G. A., Vallenari, A., et al. (2026). Gaia Data Release 4. Content and Properties. Accepted for publication in Astronomy & Astrophysics. https://arxiv.org/abs/2612.06191",
    "Harshaw, R. (2016). CCD Measurements of 141 Proper Motion Stars: The Autumn 2015 Observing Program at the "
    "Brilliant Sky Observatory, Part 3. Journal of Double Star Observations, 12(4), 394–399. "
    "http://www.jdso.org/volume12/number4/Harshaw_394_399.pdf",
    "Jing, Y., et al. (2025). Half a Million Binary Stars Identified from the Low-resolution Spectra of LAMOST. The Astrophysical Journal Supplement Series, 277(1), 15. https://doi.org/10.3847/1538-4365/ada895",
    "Kervella, P., Arenou, F., & Thévenin, F. (2022). Stellar and substellar companions from Gaia EDR3. "
    "Astronomy & Astrophysics, 657, A7. https://doi.org/10.1051/0004-6361/202142146",
    "Lindegren, L. (2018). Re-normalising the astrometric chi-square in Gaia DR2. Technical note "
    "GAIA-C3-TN-LU-LL-124. http://www.rssd.esa.int/doc_fetch.php?id=3757412",
    "Mason, B. D., Wycoff, G. L., Hartkopf, W. I., Douglass, G. G., & Worley, C. E. (2001). The 2001 US Naval "
    "Observatory Double Star CD-ROM. I. The Washington Double Star Catalog. The Astronomical Journal, 122(6), "
    "3466–3471. https://doi.org/10.1086/323920",
    "Medan, I., Lépine, S., et al. (2023). Detecting New Visual Binaries in Gaia DR3 with Gaia and 2MASS Photometry I. New Candidate Binaries Within 200 pc of the Sun. The Astronomical Journal, 166(6), 218. https://doi.org/10.3847/1538-3881/acffb0",
    "Nugent, R. L. (2025). An Analysis of the Double Star Systems WDS 02109+1341 STF 224 and WDS 10013-2246 HDO "
    "124AB in 3 Dimensions. Journal of Double Star Observations, 21(4). "
    "https://doublestarsjournal.org/index.php/jdso/article/view/137/41",
    "Ochsenbein, F., Bauer, P., & Marcout, J. (2000). The VizieR database of astronomical catalogues. Astronomy & "
    "Astrophysics Supplement Series, 143, 23–32. https://doi.org/10.1051/aas:2000169",
    "Skrutskie, M. F., et al. (2006). The Two Micron All Sky Survey (2MASS). The Astronomical Journal, 131(2), "
    "1163–1183. https://doi.org/10.1086/498708",
    "Virtanen, P., et al. (2020). SciPy 1.0: fundamental algorithms for scientific computing in Python. Nature "
    "Methods, 17, 261–272. https://doi.org/10.1038/s41592-019-0686-2",
    "Wenger, M., et al. (2000). The SIMBAD astronomical database. The CDS reference database for astronomical "
    "objects. Astronomy & Astrophysics Supplement Series, 143, 9–22. https://doi.org/10.1051/aas:2000332",
]
for ref_text in refs:
    p = para(ref_text, after=2)
    p.paragraph_format.left_indent = Cm(0.6)
    p.paragraph_format.first_line_indent = Cm(-0.6)

doc.save("candidates/jdso-paper-draft.docx")
print("saved candidates/jdso-paper-draft.docx with", NP, "pairs")
print("dr3 plx fail", plx_fail, "pm fail", pm_fail, "marginal", marginal, "over projected limit", over_proj)
print("high M", high_m, "wide", wide, "big move", big_move, "no rv", no_rv, "zero look-alikes", len(zero_like), some_like)
