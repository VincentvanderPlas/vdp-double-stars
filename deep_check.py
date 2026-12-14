"""Check the pairs with verdict "new" in data/shortlist.csv against every catalogue in VizieR.

  .venv\\Scripts\\python deep_check.py

For both stars of each pair it asks VizieR (the mirror at Harvard) two things:
  1. Which VizieR catalogues tagged "multiple stars" or "proper motions" hold an object
     within 3 arcsec?
     Catalogues whose title is about doubles, binaries, companions or moving pairs
     are listed, because any of them may already contain the pair.
  2. What did the previous Gaia release (DR3) know about the star? A star with no
     distance in DR3 could not be tested as a pair before DR4.

Writes data/deep_check.csv. No AI involved.
"""
import csv
import re
import sys
import time
from pathlib import Path

import requests

VIZ = "https://vizier.cfa.harvard.edu/viz-bin/asu-tsv"
RADIUS = 3
KEYWORDS = ["Multiple_Stars", "Proper_Motions"]   # VizieR subject tags that cover pair catalogues
PAIR_WORDS = re.compile(
    r"binar|double|multiple|companion|wide pair|pairs|co-?moving|common proper|duplicity|visual orbit|WDS",
    re.I)
# general surveys that carry a "double" word in the title but list single stars
IGNORE = re.compile(r"Hipparcos and Tycho|Tycho-2|Tycho Double", re.I)


def get(params, tries=4):
    for k in range(tries):
        try:
            r = requests.get(VIZ, params=params, timeout=180)
            if r.ok and r.text.strip():
                return r.text
        except requests.RequestException:
            pass
        time.sleep(5 * (k + 1))
    sys.exit(f"VizieR did not answer for {params}")


def catalogues_at(ra, dec):
    """Every VizieR catalogue with an object within RADIUS of the position: {name: title}."""
    from concurrent.futures import ThreadPoolExecutor

    def one(kw):             # a search without a keyword times out on the mirror
        text = get({"-meta": "", "-kw.Astronomy": kw, "-c": f"{ra} {dec:+}", "-c.rs": RADIUS})
        return re.findall(r"^#Name: (\S+)\n#Title: (.*)$", text, re.M)

    found = {}
    with ThreadPoolExecutor(len(KEYWORDS)) as ex:
        for hits in ex.map(one, KEYWORDS):
            found.update({n: title.strip() for n, title in hits})
    return found


def dr3_status(ra, dec):
    """What the previous Gaia release measured for the star nearest to this position."""
    text = get({"-source": "I/355/gaiadr3", "-c": f"{ra} {dec:+}", "-c.rs": 0.8,
                "-out": "Source,Plx,pmRA,Gmag,RUWE", "-sort": "_r"})
    rows = [l.split("\t") for l in text.splitlines() if l and l[0] not in "#-" and "\t" in l]
    rows = [r for r in rows if r[0].strip().isdigit()]
    if not rows:
        return "not in DR3"
    plx, ruwe = rows[0][1].strip(), rows[0][4].strip()
    return f"plx {plx} ruwe {ruwe}" if plx else "in DR3 without distance"


def main():
    import live

    src = Path("data/shortlist.csv")
    rows = [r for r in csv.DictReader(src.open(newline="")) if r["verdict"] == "new"]
    # pairs that a telescope can split come first
    rows.sort(key=lambda r: (float(r["sep_arcsec"]) < 2, float(r["g_secondary"])))
    first = sys.argv[1:]                               # pairs to do first, by primary_id
    rows.sort(key=lambda r: r["primary_id"] not in first)
    out = Path("data/deep_check.csv")
    head = ["primary_id", "secondary_id", "ra", "dec", "sep_arcsec", "g_primary", "g_secondary",
            "catalogues_primary", "catalogues_secondary", "dr3_primary", "dr3_secondary",
            "pair_catalogues", "deep_verdict"]
    done = set()
    if out.exists():                                    # go on where an earlier run stopped
        old = list(csv.DictReader(out.open(newline="", encoding="utf-8")))
        if old and list(old[0].keys()) == head:
            done = {r["primary_id"] + r["secondary_id"] for r in old}
        else:
            out.unlink()
    print(len(rows), "pairs to check,", len(done), "already done")
    new_file = not out.exists()
    with out.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(head)
        for n, r in enumerate(rows, 1):
            if r["primary_id"] + r["secondary_id"] in done:
                continue
            what = f"Pair {n}: two stars {r['sep_arcsec'].replace('.', ',')} arcsec apart"
            live.tick(f"{what}. Asking VizieR which catalogues know these two stars", n - 1, len(rows))
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(2) as ex:
                f1 = ex.submit(catalogues_at, float(r["ra"]), float(r["dec"]))
                f2 = ex.submit(catalogues_at, float(r["ra2"]), float(r["dec2"]))
                c1, c2 = f1.result(), f2.result()
            live.tick(f"{what}. Brighter star is in {len(c1)} catalogues, fainter star in {len(c2)}. "
                      "Looking up the previous Gaia release", n - 1, len(rows))
            d1 = dr3_status(float(r["ra"]), float(r["dec"]))
            d2 = dr3_status(float(r["ra2"]), float(r["dec2"]))
            hits = {k: v for k, v in {**c1, **c2}.items()
                    if PAIR_WORDS.search(v) and not IGNORE.search(v)}
            verdict = "in no pair catalogue" if not hits else "look at these catalogues"
            w.writerow([r["primary_id"], r["secondary_id"], r["ra"], r["dec"], r["sep_arcsec"],
                        r["g_primary"], r["g_secondary"], len(c1), len(c2), d1, d2,
                        " | ".join(f"{k}: {v}" for k, v in sorted(hits.items())), verdict])
            f.flush()
            live.tick(f"{what}. " + ("None of them is a list of double stars. Still a candidate"
                                     if not hits else f"{len(hits)} catalogue(s) about pairs mention it. Needs a look"),
                      n, len(rows))
            print(f"{n}/{len(rows)} sep {r['sep_arcsec']:>7}  {len(c1):>3}+{len(c2):<3} catalogues  "
                  f"DR3: {d1} / {d2}  ->  {verdict} {list(hits)[:4]}", flush=True)
            time.sleep(1)
    print("saved", out)


if __name__ == "__main__":
    main()
