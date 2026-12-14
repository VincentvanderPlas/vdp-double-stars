"""Write candidates/vdp-explainer.html: the reported pairs explained for a beginner.

  .venv\\Scripts\\python make_explainer.py

Reads candidates/vdp-pairs-evidence.csv and candidates/img/. Run fetch_images.py first.
"""
import csv
import html
import math
from pathlib import Path

LY = 3261.56          # light years = LY / parallax in mas
rows = list(csv.DictReader(open("candidates/vdp-pairs-evidence.csv", newline="")))
fields = {r["no"]: float(r["field_arcsec"]) for r in csv.DictReader(open("candidates/img/fields.csv", newline=""))}


def nl(v, n=0):
    """European number: 1.234,5"""
    s = f"{v:,.{n}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def f(r, k):
    return float(r[k]) if r[k] else None


pairs = []
for r in rows:
    p1, p2 = f(r, "plx_primary_mas"), f(r, "plx_secondary_mas")
    o1, o2 = f(r, "dr3_plx_primary_mas"), f(r, "dr3_plx_secondary_mas")
    hidden = "nss" in r["astrometry_origin_primary"] or "nss" in r["astrometry_origin_secondary"]
    pairs.append({
        "no": r["no"], "name": r["wds_style_designation"], "top": r["shown_in_mail"] == "yes",
        "sep": f(r, "sep_arcsec"), "pa": f(r, "pa_deg"), "au": f(r, "projected_sep_au"),
        "g1": f(r, "g_primary"), "g2": f(r, "g_secondary"),
        "ly": LY / ((p1 + p2) / 2), "new_gap": abs(LY / p1 - LY / p2),
        "old_gap": abs(LY / o1 - LY / o2) if o1 and o2 else None,
        "old1": LY / o1 if o1 else None, "old2": LY / o2 if o2 else None, "new1": LY / p1, "new2": LY / p2,
        "rv": r["rv_diff_sigma"] != "", "rv1": f(r, "rv_primary_kms"), "rv2": f(r, "rv_secondary_kms"),
        "photo": r["twomass_result"], "photo_year": r["twomass_epoch"], "hidden": hidden,
        "hidden_star": "A" if "nss" in r["astrometry_origin_primary"] else "B",
    })
pairs.sort(key=lambda p: int(p["no"]))
by_no = {p["no"]: p for p in pairs}
NP = len(pairs)
DES = {r["wds_style_designation"]: r["no"] for r in rows}
n_hidden = sum(p["hidden"] for p in pairs)
n_rv = sum(p["rv"] for p in pairs)
n_photo = sum(p["photo"] == "consistent_with_cpm" for p in pairs)

CHECK = '<svg class="ic" viewBox="0 0 16 16"><path d="M3 8.5l3.2 3.2L13 4.8" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
DASH = '<svg class="ic" viewBox="0 0 16 16"><path d="M4 8h8" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'


def chip(ok, text, why=""):
    cls = "chip ok" if ok else "chip na"
    return f'<span class="{cls}" title="{html.escape(why)}">{CHECK if ok else DASH}{text}</span>'


def card(p):
    F = fields[p["no"]]
    e = p["sep"] / 2 * math.sin(math.radians(p["pa"]))      # east offset of B from the centre, arcsec
    n = p["sep"] / 2 * math.cos(math.radians(p["pa"]))
    ax, ay = 50 + e / F * 100, 50 + n / F * 100             # east is left, north is up
    bx, by = 50 - e / F * 100, 50 - n / F * 100
    photo = {"consistent_with_cpm": (True, "Old photo agrees", f"A survey photo from {p['photo_year'][:4]} shows the same gap"),
             "not_significant": (False, "Old photo: can't tell", "These stars move too slowly for the old photo to prove anything"),
             "unresolved": (False, "Old photo: too close", "The old survey sees the two stars as one dot")}[p["photo"]]
    chips = "".join([
        chip(True, "Same distance", f"Both stars are {nl(p['ly'])} light years away"),
        chip(True, "Same sideways motion", "Both stars drift across the sky in the same direction at the same speed"),
        chip(p["rv"], "Same speed toward us" if p["rv"] else "Speed toward us: no data",
             f"{nl(p['rv1'], 1)} and {nl(p['rv2'], 1)} km per second" if p["rv"] else "Gaia measured it for one star only"),
        chip(*photo)])
    badge = '<span class="badge blue">Shown in the mail</span>' if p["top"] else ""
    triple = (f'<p class="note"><b>Hidden third star.</b> Star {p["hidden_star"]} is itself two stars in a tight orbit, '
              'too close together to see apart.</p>') if p["hidden"] else \
             '<p class="note muted">No hidden third star found in this pair.</p>'
    return f"""<article class="card pair">
<div class="phead"><div><span class="num">Pair {p['no']}</span>{badge}</div><span class="muted mono">{p['name']}</span></div>
<figure><img src="img/pair-{p['no']}.jpg" alt="Photo of pair {p['no']}">
<span class="lab" style="left:{ax:.1f}%;top:{ay:.1f}%">A</span><span class="lab" style="left:{bx:.1f}%;top:{by:.1f}%">B</span>
<figcaption>Real photo. The picture is {nl(F)} arcseconds wide.</figcaption></figure>
<dl><div><dt>Gap on the sky</dt><dd>{nl(p['sep'], 2)} arcsec</dd></div>
<div><dt>Distance from Earth</dt><dd>{nl(p['ly'])} light years</dd></div>
<div><dt>Real gap between them</dt><dd>{nl(p['au'])} × Earth to Sun</dd></div>
<div><dt>Brightness</dt><dd>{nl(p['g1'], 1)} and {nl(p['g2'], 1)}</dd></div></dl>
<div class="chips">{chips}</div>{triple}</article>"""


# ---- chart: how far apart in depth the two stars seemed, old data against new data
chart_rows = sorted(pairs, key=lambda p: -(p["old_gap"] or 0))
W, LEFT, RIGHT, ROW = 760, 70, 60, 34
xmax = 120
sx = lambda v: LEFT + min(v, xmax) / xmax * (W - LEFT - RIGHT)
H = 46 + ROW * len(chart_rows) + 34
g = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Depth gap per pair in old and new Gaia data">']
for t in range(0, xmax + 1, 20):
    g.append(f'<line x1="{sx(t)}" y1="34" x2="{sx(t)}" y2="{H - 30}" class="grid"/>'
             f'<text x="{sx(t)}" y="{H - 12}" class="tick" text-anchor="middle">{t}</text>')
g.append(f'<text x="{sx(xmax / 2)}" y="16" class="tick" text-anchor="middle">light years between the two stars, in depth</text>')
for i, p in enumerate(chart_rows):
    y = 46 + ROW * i + ROW / 2
    g.append(f'<text x="{LEFT - 12}" y="{y + 4}" class="rowlab" text-anchor="end">Pair {p["no"]}</text>')
    x0, x1 = sx(p["old_gap"]), sx(p["new_gap"])
    tip = (f"Pair {p['no']}. Old data: star A at {nl(p['old1'])} and star B at {nl(p['old2'])} light years. "
           f"New data: {nl(p['new1'])} and {nl(p['new2'])}.")
    g.append(f'<g><title>{tip}</title><rect x="{LEFT}" y="{y - ROW / 2}" width="{W - LEFT - RIGHT}" height="{ROW}" fill="transparent"/>'
             f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" class="link"/>'
             f'<circle cx="{x0}" cy="{y}" r="6" class="old"/><circle cx="{x1}" cy="{y}" r="6" class="new"/>'
             f'<text x="{max(x0, x1) + 12}" y="{y + 4}" class="val">{nl(p["old_gap"])} → {nl(p["new_gap"], 1)}</text></g>')
g.append("</svg>")
chart = "".join(g)

big = sorted(pairs, key=lambda p: -(p["old_gap"] or 0))
qc = {r["no"]: r for r in csv.DictReader(open("candidates/quality-checks.csv", newline=""))}   # from quality_checks.py
old_fail = [n for n in sorted(qc, key=int) if float(qc[n]["dr3_plx_diff_sigma"]) > 3 or qc[n]["dr3_pm_test"] == "fail"]
old_pass = [n for n in sorted(qc, key=int) if n not in old_fail]
hid_fail = [n for n in old_fail if by_no[n]["hidden"]]
nohid_fail = [n for n in old_fail if not by_no[n]["hidden"]]
n_shrunk = len(old_fail)
ex = by_no["2"]
shr = [p for p in pairs if p['old_gap'] and p['old_gap'] > 3 * max(p['new_gap'], 1)]
n_both = sum(p['hidden'] for p in shr)
no_hidden_shrunk = ' and '.join(p['no'] for p in sorted(shr, key=lambda p: int(p['no'])) if not p['hidden'])

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Double Stars Gaia: {NP} pairs of stars that are in no catalogue</title>
<meta name="description" content="{NP} pairs of stars found in the Gaia DR4 data of December 2026 that are in no catalogue, explained for a beginner. With the code and the data.">
<link rel="canonical" href="https://vincentvanderplas.com/double-stars-gaia/">
<meta property="article:modified_time" content="2026-12-14">
<style>
:root{{--bg:#fff;--fg:#09090b;--muted:#71717a;--line:#e4e4e7;--soft:#f4f4f5;--blue:#257de0;--orange:#f47230;--green:#15803d}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 Inter,ui-sans-serif,system-ui,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}}
main{{max-width:1080px;margin:0 auto;padding:48px 24px 80px}}
h1{{font-size:34px;line-height:1.15;letter-spacing:-.02em;margin:0 0 10px;font-weight:650}}
h2{{font-size:22px;letter-spacing:-.01em;margin:56px 0 6px;font-weight:650}}
h3{{font-size:15px;margin:0 0 6px;font-weight:600}}
p{{margin:0 0 12px}}.lead{{font-size:17px;color:var(--muted);max-width:720px}}.muted{{color:var(--muted)}}
.mono{{font:12.5px ui-monospace,Consolas,monospace}}
.card{{border:1px solid var(--line);border-radius:12px;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.04);padding:20px}}
.grid3{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}}.grid2{{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}}
.grid4{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}}
@media(max-width:900px){{.grid3,.grid4{{grid-template-columns:repeat(2,1fr)}}}}
@media(max-width:620px){{.grid3,.grid2,.grid4{{grid-template-columns:1fr}}}}
.stat b{{display:block;font-size:30px;letter-spacing:-.02em;font-weight:650;line-height:1.1}}
.stat span{{color:var(--muted);font-size:13.5px}}
.badge{{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:1px 9px;font-size:12px;font-weight:500;margin-left:8px;vertical-align:2px}}
.badge.blue{{background:#eff6ff;border-color:#bfdbfe;color:#1d4ed8}}
.steps{{counter-reset:s;display:grid;gap:0;margin-top:14px}}
.step{{display:grid;grid-template-columns:110px 1fr;gap:16px;padding:12px 0;border-top:1px solid var(--line);align-items:baseline}}
.step b{{font-size:20px;font-weight:650;font-variant-numeric:tabular-nums;text-align:right}}
.step.last b{{color:var(--blue)}}
svg.dia{{width:100%;height:auto;display:block;margin:6px 0 4px}}
.cap{{font-size:12.5px;color:var(--muted)}}
.test .n{{display:inline-flex;width:24px;height:24px;border-radius:999px;background:var(--fg);color:#fff;font-size:12.5px;font-weight:600;align-items:center;justify-content:center;margin-right:8px}}
.test .score{{margin-top:10px;font-size:13px;color:var(--muted);border-top:1px solid var(--line);padding-top:10px}}
.test .score b{{color:var(--fg)}}
svg.chart{{width:100%;height:auto;display:block}}
.chart .grid{{stroke:var(--line);stroke-width:1}}.chart .tick{{fill:var(--muted);font-size:12px}}
.chart .rowlab{{fill:var(--fg);font-size:13px}}.chart .val{{fill:var(--fg);font-size:12.5px;font-variant-numeric:tabular-nums}}
.chart .link{{stroke:#d4d4d8;stroke-width:2}}.chart .old{{fill:#fff;stroke:var(--orange);stroke-width:2.5}}
.chart .new{{fill:var(--blue);stroke:#fff;stroke-width:2}}.chart g:hover .link{{stroke:#a1a1aa}}
.legend{{display:flex;gap:20px;font-size:13px;color:var(--muted);margin:4px 0 10px;flex-wrap:wrap}}
.legend i{{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:6px;vertical-align:-1px}}
.pair{{padding:16px}}.phead{{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}}
.num{{font-weight:650;font-size:16px}}
figure{{margin:0;position:relative}}figure img{{width:100%;aspect-ratio:1/1;display:block;border-radius:8px;background:#000}}
figcaption{{font-size:12px;color:var(--muted);margin-top:6px}}
.lab{{position:absolute;transform:translate(-50%,-190%);color:#fff;font-size:12px;font-weight:600;text-shadow:0 0 4px #000}}
dl{{margin:12px 0 0;display:grid;gap:0}}dl div{{display:flex;justify-content:space-between;border-top:1px solid var(--line);padding:6px 0;font-size:13.5px}}
dt{{color:var(--muted)}}dd{{margin:0;font-variant-numeric:tabular-nums;font-weight:500}}
.chips{{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}}
.chip{{display:inline-flex;align-items:center;gap:5px;border:1px solid var(--line);border-radius:999px;padding:2px 9px 2px 7px;font-size:12px}}
.chip.ok{{color:var(--green);border-color:#bbf7d0;background:#f0fdf4}}.chip.na{{color:var(--muted);background:var(--soft)}}
.ic{{width:12px;height:12px}}
.note{{font-size:13px;margin:12px 0 0;padding-top:10px;border-top:1px solid var(--line)}}
.callout{{background:var(--soft);border-radius:12px;padding:18px 20px;margin-top:16px}}
.callout p:last-child{{margin:0}}
ul{{margin:0;padding-left:18px}}li{{margin-bottom:6px}}
.words dt{{font-weight:600;color:var(--fg)}}.words div{{display:block}}.words dd{{color:var(--muted);font-weight:400;margin-bottom:4px}}
</style></head><body><main>

<p class="muted" style="margin:0 0 8px">Found on 14 December 2026 in the new Gaia star data by Vincent van der Plas</p>
<h1>{NP} pairs of stars that are in no catalogue</h1>
<p class="lead">Each pair is two stars that travel through space together. This page shows what we found, how we know the stars belong together and why nobody could have found them before this month.</p>
<p style="margin-top:14px">The code and the data are public: <a href="https://github.com/VincentvanderPlas/vdp-double-stars" style="color:inherit;font-weight:600">github.com/VincentvanderPlas/vdp-double-stars</a></p>

<div class="grid3" style="margin-top:28px">
<div class="card stat"><b>{nl(19385)}</b><span>stars searched, in a strip of sky in the constellation Taurus</span></div>
<div class="card stat"><b>{NP}</b><span>pairs that are in none of the catalogues we checked</span></div>
<div class="card stat"><b>{n_shrunk} of {NP}</b><span>fail the same search on the old data. That is why nobody listed them before</span></div>
</div>

<h2>What a pair of stars is</h2>
<p class="lead">Two stars can look close together for two reasons. Only one of them makes a real pair.</p>
<div class="grid2" style="margin-top:16px">
<div class="card"><h3>A real pair</h3>
<svg class="dia" viewBox="0 0 400 150"><circle cx="150" cy="80" r="11" fill="#257de0"/><circle cx="215" cy="80" r="8" fill="#f47230"/>
<path d="M150 62 L190 30" stroke="#09090b" stroke-width="2" marker-end="url(#a)"/><path d="M215 64 L255 32" stroke="#09090b" stroke-width="2" marker-end="url(#a)"/>
<ellipse cx="182" cy="80" rx="62" ry="26" fill="none" stroke="#d4d4d8" stroke-dasharray="4 5"/>
<defs><marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#09090b"/></marker></defs>
<text x="150" y="112" font-size="12" text-anchor="middle" fill="#71717a">A</text><text x="215" y="112" font-size="12" text-anchor="middle" fill="#71717a">B</text></svg>
<p>The two stars are at the same distance from us and move in the same direction at the same speed. Gravity holds them together and they circle each other, often once in thousands of years.</p></div>
<div class="card"><h3>Two strangers in the same direction</h3>
<svg class="dia" viewBox="0 0 400 150"><circle cx="150" cy="80" r="11" fill="#257de0"/><circle cx="215" cy="80" r="4" fill="#a1a1aa"/>
<path d="M150 62 L190 30" stroke="#09090b" stroke-width="2" marker-end="url(#a)"/><path d="M219 84 L236 108" stroke="#09090b" stroke-width="2" marker-end="url(#a)"/>
<text x="150" y="112" font-size="12" text-anchor="middle" fill="#71717a">near</text><text x="205" y="62" font-size="12" text-anchor="middle" fill="#71717a">far behind</text></svg>
<p>One star is far behind the other and each goes its own way. From Earth they only seem to sit next to each other, like a street lamp in front of a distant tower.</p></div>
</div>
<p class="cap" style="margin-top:8px">Drawings, not to scale.</p>

<h2>The four tests</h2>
<p class="lead">To tell a real pair from two strangers we test what the two stars have in common. The more tests a pair passes, the stronger it is.</p>
<div class="grid4" style="margin-top:16px">
<div class="card test"><h3><span class="n">1</span>Same distance</h3><p>The Gaia satellite measures how far each star is. In a real pair both numbers are the same.</p><p class="score"><b>{NP} of {NP}</b> pass</p></div>
<div class="card test"><h3><span class="n">2</span>Same sideways motion</h3><p>Every star drifts slowly across the sky. In a real pair both drift the same way at the same speed.</p><p class="score"><b>{NP} of {NP}</b> pass</p></div>
<div class="card test"><h3><span class="n">3</span>Same speed toward us</h3><p>Gaia also measures how fast a star comes toward us or moves away. It has to match too.</p><p class="score"><b>{n_rv} of {NP}</b> pass. For the other {NP - n_rv} Gaia has no number for one of the stars</p></div>
<div class="card test"><h3><span class="n">4</span>An old photo agrees</h3><p>A survey photographed this sky around the year 2000. If the gap between the stars is still the same, they moved together for 17 to 20 years.</p><p class="score"><b>{n_photo} of {NP}</b> clearly. The others move too slowly for that photo to add much</p></div>
</div>
<div class="callout"><p><b>How much test 4 adds.</b> Tests 1 to 3 all come from the same satellite. Test 4 comes from a different telescope, 17 to 20 years earlier, and shows the same picture. It is far less precise than Gaia, so it is a second look and no extra proof.</p></div>

<h2>Why now and not before</h2>
<p class="lead">The new Gaia data came out on 2 December 2026. In the old data the two stars of most pairs did not match in distance or in motion. In most cases the cause is a star that nobody could see.</p>
<div class="grid3" style="margin-top:16px">
<div class="card"><h3>1. What is really there</h3>
<svg class="dia" viewBox="0 0 300 150"><circle cx="110" cy="75" r="26" fill="none" stroke="#d4d4d8" stroke-dasharray="4 5"/>
<circle cx="98" cy="75" r="11" fill="#257de0"/><circle cx="136" cy="75" r="5" fill="#a1a1aa"/><circle cx="235" cy="75" r="8" fill="#f47230"/>
<text x="98" y="118" font-size="12" text-anchor="middle" fill="#71717a">A</text><text x="140" y="60" font-size="11" fill="#71717a">hidden</text><text x="235" y="118" font-size="12" text-anchor="middle" fill="#71717a">B</text></svg>
<p>Star A has a small partner very close to it. The two circle each other. From Earth they look like one star.</p></div>
<div class="card"><h3>2. What the old data saw</h3>
<svg class="dia" viewBox="0 0 300 150"><path d="M72 75 q13 -22 26 0 t26 0" fill="none" stroke="#257de0" stroke-width="2.5"/><circle cx="98" cy="75" r="11" fill="#257de0" opacity=".35"/>
<circle cx="235" cy="75" r="8" fill="#f47230"/><text x="98" y="118" font-size="12" text-anchor="middle" fill="#71717a">A wobbles</text><text x="235" y="118" font-size="12" text-anchor="middle" fill="#71717a">B</text></svg>
<p>The hidden partner pulls star A back and forth. Gaia measures distance from tiny shifts in position, so the wobble spoiled the distance of star A.</p></div>
<div class="card"><h3>3. What the new data does</h3>
<svg class="dia" viewBox="0 0 300 150"><circle cx="110" cy="75" r="26" fill="none" stroke="#257de0" stroke-width="1.5"/>
<circle cx="98" cy="75" r="11" fill="#257de0"/><circle cx="235" cy="75" r="8" fill="#f47230"/>
<path d="M122 75 L222 75" stroke="#15803d" stroke-width="2" stroke-dasharray="2 4"/><text x="172" y="66" font-size="11" text-anchor="middle" fill="#15803d">same distance</text>
<text x="98" y="118" font-size="12" text-anchor="middle" fill="#71717a">A</text><text x="235" y="118" font-size="12" text-anchor="middle" fill="#71717a">B</text></svg>
<p>The new release has more years of measurements. It can work out the wobble and remove it. The true distance of star A appears and it equals that of star B.</p></div>
</div>
<p class="cap" style="margin-top:8px">Drawings, not to scale.</p>

<div class="card" style="margin-top:16px">
<h3>The same thing in real numbers</h3>
<p class="muted">How many light years the two stars of each pair seemed to be apart in depth. Old data against new data. Hover over a row for the distances.</p>
<div class="legend"><span><i style="border:2.5px solid var(--orange);background:#fff"></i>old Gaia data, 2022</span><span><i style="background:var(--blue)"></i>new Gaia data, 2026</span></div>
{chart}
<p class="cap">Example, pair 2: the old data put star A at {nl(ex['old1'])} light years and star B at {nl(ex['old2'])}. That is {nl(ex['old_gap'])} light years apart, so two strangers. The new data puts them at {nl(ex['new1'])} and {nl(ex['new2'])}.</p>
</div>
<div class="callout"><p><b>What this means.</b> I ran the same search on the old data of these {2 * NP} stars. {n_shrunk} of the {NP} pairs fail it: the distances or the motions of the two stars did not match. A search on the old data had to throw them out. They are new because the proof only exists since 2 December 2026.</p>
<p><b>The hidden star.</b> In {len(hid_fail)} of those {n_shrunk} pairs the new data found the hidden partner. In pair {" and ".join(nohid_fail)} it found none, but one of its stars shows signs of one.</p>
<p><b>Part of this is built in.</b> We picked these pairs because older lists do not have them, so failing on the old data is partly expected. The stronger sign is the hidden star: it shows up in {len(hid_fail)} of our {NP} pairs, against 38 of all 328 pairs the search found.</p></div>

<h2>How 19.385 stars became {NP} pairs</h2>
<p class="lead">Finding pairs is easy. Most of the work was removing every pair that someone had already listed.</p>
<div class="card" style="margin-top:16px"><div class="steps">
<div class="step" style="border-top:0"><b>{nl(19385)}</b><span>stars within about 1.600 light years, bright enough for an amateur telescope</span></div>
<div class="step"><b>328</b><span>pairs that pass tests 1 and 2</span></div>
<div class="step"><b>221</b><span>left after removing the 107 that are in the official catalogue of double stars</span></div>
<div class="step"><b>37</b><span>left after the catalogue's supplement, a professional list of 1,8 million pairs, a database of named stars and a test for star clusters</span></div>
<div class="step"><b>25</b><span>left after a library of published star catalogues, which caught 12 pairs from lists of 2022, 2023 and 2025</span></div>
<div class="step"><b>11</b><span>left after keeping only pairs wide enough to see apart and with matching speed toward us</span></div>
<div class="step last"><b>{NP}</b><span>left after keeping only pairs that an older survey also shows as two separate stars. The other 2 are set aside for follow-up</span></div>
</div></div>

<h2>The {NP} pairs</h2>
<p class="lead">A is the brighter star and B the fainter one. North is up and east is left. Hover over a label under a photo to see the numbers behind it.</p>
<div class="grid3" style="margin-top:16px">{"".join(card(p) for p in pairs)}</div>

<h2>What is not certain yet</h2>
<div class="card"><ul>
<li><b>No astronomer has checked this.</b> The keeper of the official catalogue decides whether a pair is accepted.</li>
<li><b>"In no catalogue" means the sources we checked.</b> A paper written in the past weeks on the new data could already hold some of these pairs.</li>
<li><b>The widest pairs carry a small chance of being a coincidence.</b> For pairs {", ".join(p["no"] for p in pairs if p["au"] >= 5000)} (the ones more than 5.000 times the Earth to Sun distance apart) that chance is about 1 in 100 each.</li>
<li><b>We cannot prove the stars orbit each other.</b> The data show they travel together. Whether gravity holds them takes more precise speeds.</li>
<li><b>We searched 4 of 2.813 files.</b> This is a small corner of the sky.</li>
</ul></div>

<h2>Words on this page</h2>
<div class="card"><dl class="words">
<div><dt>Arcsecond</dt><dd>A measure for small angles on the sky. The full Moon is about 1.800 arcseconds wide.</dd></div>
<div><dt>Light year</dt><dd>The distance light travels in one year, about 9.500 billion kilometres.</dd></div>
<div><dt>Earth to Sun</dt><dd>150 million kilometres. Pluto is about 40 times that far from the Sun.</dd></div>
<div><dt>Brightness</dt><dd>In magnitudes. A higher number is a fainter star. The eye sees down to 6 and a small telescope to about 13.</dd></div>
<div><dt>Gaia</dt><dd>A European satellite that measured the position, distance and motion of almost 2 billion stars.</dd></div>
</dl></div>
</main></body></html>"""
Path("candidates/vdp-explainer.html").write_text(page, encoding="utf-8")
print("saved candidates/vdp-explainer.html")
for p in chart_rows:
    print(p["no"], "old gap", None if p["old_gap"] is None else round(p["old_gap"], 1), "new gap", round(p["new_gap"], 1), "hidden", p["hidden"])
