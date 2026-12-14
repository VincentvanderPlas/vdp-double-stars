"""Download a real photo of every pair in candidates/vdp-pairs-evidence.csv from Pan-STARRS.

  .venv\\Scripts\\python fetch_images.py

Writes candidates/img/pair-<no>.jpg (green filter, north up, east left) and
candidates/img/fields.csv with the width of each picture in arcsec.
"""
import csv
import math
from pathlib import Path

import requests

PS1 = "https://ps1images.stsci.edu/cgi-bin"
out = Path("candidates/img")
out.mkdir(parents=True, exist_ok=True)
fields = [["no", "field_arcsec"]]
for p in csv.DictReader(open("candidates/vdp-pairs-evidence.csv", newline="")):
    ra, dec, sep, pa = (float(p[k]) for k in ("ra_primary_deg", "dec_primary_deg", "sep_arcsec", "pa_deg"))
    # centre of the picture = halfway between the two stars
    cra = ra + sep / 2 * math.sin(math.radians(pa)) / 3600 / math.cos(math.radians(dec))
    cdec = dec + sep / 2 * math.cos(math.radians(pa)) / 3600
    field = min(max(40, 2.4 * sep), 160)
    listing = requests.get(f"{PS1}/ps1filenames.py", params={"ra": cra, "dec": cdec, "filters": "g"}, timeout=120).text
    name = listing.splitlines()[1].split()[7]
    img = requests.get(f"{PS1}/fitscut.cgi", params={"red": name, "ra": cra, "dec": cdec, "size": int(field / 0.25),
                                                     "output_size": 400, "format": "jpg", "autoscale": 99.9}, timeout=180)
    img.raise_for_status()
    (out / f"pair-{p['no']}.jpg").write_bytes(img.content)
    fields.append([p["no"], f"{field:.0f}"])
    print("pair", p["no"], f"{field:.0f} arcsec", len(img.content), "bytes", flush=True)
csv.writer(open(out / "fields.csv", "w", newline="")).writerows(fields)
