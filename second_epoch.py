"""Independent check of the pairs in candidates/vdp-pairs.csv with an older sky survey.

  .venv\\Scripts\\python second_epoch.py

Gaia DR4 says the two stars of a pair move together. This script tests that claim
with positions that have nothing to do with Gaia:
  2MASS       infrared survey, pictures taken 1997-2001

(The Pan-STARRS catalogue would be a second one, but the VizieR mirror at Harvard
does not serve it. Add it to SURVEYS when a mirror does.)

For each survey it measures the gap and the angle between the two stars at that
date and compares them with Gaia at 2017.5. If the fainter star were an unrelated
background star standing still, the gap would have changed by (motion of the
brighter star) x (years between the two dates). A real pair keeps its gap.

Writes candidates/second-epoch.csv. No AI involved.
"""
import csv
import math
import sys
import time

import requests

VIZ = "https://vizier.cfa.harvard.edu/viz-bin/asu-tsv"
GAIA_EPOCH = 2017.5
SURVEYS = {
    # name: (VizieR table, columns, function row -> (ra, dec, year), position error per star in arcsec)
    "2MASS": ("II/246/out", "RAJ2000,DEJ2000,JD,Jmag",
              lambda r: (float(r[0]), float(r[1]), 2000 + (float(r[2]) - 2451545.0) / 365.25), 0.08),
}


def query(table, cols, ra, dec, radius):
    for k in range(4):
        try:
            r = requests.get(VIZ, params={"-source": table, "-c": f"{ra} {dec:+}", "-c.rs": radius,
                                          "-out": cols, "-out.max": 50}, timeout=120)
            if r.ok and r.text.strip():
                rows = [l.split("\t") for l in r.text.splitlines() if l and l[0] not in "#-" and "\t" in l]
                return [x for x in rows if x[0].strip()[:1].isdigit() or x[0].strip()[:1] in "+-"]
        except requests.RequestException:
            pass
        time.sleep(5 * (k + 1))
    sys.exit(f"VizieR did not answer for {table}")


def offset(ra1, dec1, ra2, dec2):
    """East and north offset of star 2 from star 1, in arcsec."""
    return ((ra2 - ra1) * math.cos(math.radians((dec1 + dec2) / 2)) * 3600, (dec2 - dec1) * 3600)


def main():
    pairs = list(csv.DictReader(open("candidates/vdp-pairs.csv", newline="")))
    out = [["no", "wds_style", "survey", "year", "years_before_gaia", "sep_then", "pa_then", "sep_gaia", "pa_gaia",
            "shift_seen_arcsec", "shift_if_unrelated_arcsec", "measurement_error_arcsec", "verdict"]]
    for p in pairs:
        ra1, dec1 = float(p["ra_deg"]), float(p["dec_deg"])
        sep, pa = float(p["sep_arcsec"]), math.radians(float(p["pa_deg"]))
        de, dn = sep * math.sin(pa), sep * math.cos(pa)            # Gaia offset of star 2 from star 1
        ra2 = ra1 + de / 3600 / math.cos(math.radians(dec1))
        dec2 = dec1 + dn / 3600
        pm = {1: (float(p["pmra1"]), float(p["pmdec1"])), 2: (float(p["pmra2"]), float(p["pmdec2"]))}
        for name, (table, cols, parse, err) in SURVEYS.items():
            found = {}
            for n, (ra, dec) in ((1, (ra1, dec1)), (2, (ra2, dec2))):
                best = None
                for row in query(table, cols, ra, dec, 6):
                    try:
                        r, d, year = parse(row)
                    except ValueError:
                        continue
                    dt = year - GAIA_EPOCH                       # negative: before Gaia
                    # where Gaia says this star was at that date
                    era = ra + pm[n][0] * dt / 3.6e6 / math.cos(math.radians(dec))
                    edec = dec + pm[n][1] * dt / 3.6e6
                    miss = math.hypot(*offset(era, edec, r, d))
                    if best is None or miss < best[0]:
                        best = (miss, r, d, year)
                if best and best[0] < 0.6:                       # the survey saw this star as its own dot
                    found[n] = best
            if len(found) < 2 or found[1][1:3] == found[2][1:3]:
                out.append([p["no"], p["wds_style"], name, "", "", "", "", p["sep_arcsec"], p["pa_deg"], "", "", "",
                            "survey shows the two stars as one dot"])
                continue
            year = (found[1][3] + found[2][3]) / 2
            e, n_ = offset(found[1][1], found[1][2], found[2][1], found[2][2])
            sep_then = math.hypot(e, n_)
            pa_then = math.degrees(math.atan2(e, n_)) % 360
            seen = math.hypot(e - de, n_ - dn)
            years = GAIA_EPOCH - year
            unrelated = math.hypot(*pm[1]) * years / 1000
            noise = err * math.sqrt(2)
            if unrelated < 3 * noise:
                verdict = "survey too coarse to tell"
            elif seen < 0.5 * unrelated and seen < 3 * noise:
                verdict = "gap unchanged: the stars moved together"
            else:
                verdict = "gap changed: look at this pair"
            out.append([p["no"], p["wds_style"], name, f"{year:.1f}", f"{years:.1f}", f"{sep_then:.2f}",
                        f"{pa_then:.1f}", p["sep_arcsec"], p["pa_deg"], f"{seen:.2f}", f"{unrelated:.2f}",
                        f"{noise:.2f}", verdict])
            print(*out[-1], sep="  ", flush=True)
            time.sleep(0.5)
    with open("candidates/second-epoch.csv", "w", newline="") as f:
        csv.writer(f).writerows(out)
    print("saved candidates/second-epoch.csv")


if __name__ == "__main__":
    main()
