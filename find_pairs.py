"""Find double stars in Gaia data that are in no catalogue yet.

Three steps, each a subcommand:

  fetch     download stars for one patch of sky from the Gaia archive (free, no login)
  bulk      the same from ESA's bulk download files, for when the archive is down
  find      pair the stars up, keep pairs that are bound by gravity, drop pairs
            already in the Washington Double Star Catalog (WDS)
  check     test the candidates against the WDS supplement and the SIMBAD database
  all       everything above in one go, for a list of sky regions
  selftest  run "find" on made-up stars with planted pairs, to prove the maths

Needs: Python 3.10+, numpy, scipy, requests. bulk also needs pyarrow, check needs astropy. No tokens, no AI.

The tests for a real pair follow El-Badry, Rix & Heintz (2021, MNRAS 506, 2269):
  1. projected separation below MAX_SEP_AU
  2. both stars at the same distance (parallax difference within 3 sigma)
  3. difference in motion small enough for a bound orbit. The constant 0.21095 is stricter
     than the paper's 0.44 (5 solar masses, circular orbit); it corresponds to 1.13 solar masses:
     dmu <= 0.21095 * parallax^1.5 / sqrt(theta)  + 2 sigma   (mas/yr, mas, arcsec)
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
import time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

TAP = "https://gea.esac.esa.int/tap-server/tap"
MAX_SEP_AU = 20_000        # WDS treats wider systems as groups, not doubles
MIN_SEP_ARCSEC = 1.0       # closer pairs are unreliable in Gaia
MAX_SEP_ARCSEC = 600.0
COLS = ["source_id", "ra", "dec", "parallax", "parallax_error", "pmra",
        "pmra_error", "pmdec", "pmdec_error", "phot_g_mean_mag", "ruwe"]
ARCSEC = np.pi / 180 / 3600


# ---------------------------------------------------------------- fetch
def fetch(args):
    import requests

    adql = (
        f"SELECT {', '.join(COLS)} FROM {args.table} "
        f"WHERE ra BETWEEN {args.ra[0]} AND {args.ra[1]} "
        f"AND dec BETWEEN {args.dec[0]} AND {args.dec[1]} "
        f"AND parallax > {args.min_parallax} AND parallax_over_error > 10 "
        f"AND phot_g_mean_mag < {args.max_mag}"
    )
    print("query:", adql)
    r = requests.post(f"{TAP}/async", data={
        "REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv",
        "PHASE": "RUN", "QUERY": adql}, timeout=120)
    r.raise_for_status()
    job = r.url
    if "/async/" not in job:
        sys.exit("The Gaia archive did not start a job. It may be overloaded. Try again later.")
    while True:
        phase = requests.get(f"{job}/phase", timeout=60).text.strip()
        print("job", phase)
        if phase in ("COMPLETED", "ERROR", "ABORTED"):
            break
        time.sleep(10)
    if phase != "COMPLETED":
        sys.exit(f"Gaia job ended as {phase}: {job}")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(requests.get(f"{job}/results/result", timeout=600).content)
    print("saved", out, f"({sum(1 for _ in out.open()) - 1} stars)")


# ---------------------------------------------------------------- bulk
CDN = "https://cdn.gea.esac.esa.int/Gaia/gdr4/GaiaSource"


def bulk(args):
    """Download whole sky regions from ESA's bulk repository. Works when the archive is down."""
    import requests
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    listing = requests.get(f"{CDN}/_data_file_sizes.txt", timeout=120).text.split()[::2]
    files = [f[2:] for f in listing if any(f"/region={r}/" in f for r in args.regions)]
    if not files:
        sys.exit("No files for those regions. Region names are in _data_file_sizes.txt.")
    raw = Path(args.raw)
    raw.mkdir(parents=True, exist_ok=True)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with out.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLS)
        for f in files:
            local = raw / Path(f).name
            if not local.exists():
                with requests.get(f"{CDN}/{f}", stream=True, timeout=600) as r:
                    r.raise_for_status()
                    with open(local, "wb") as o:
                        for chunk in r.iter_content(1 << 20):
                            o.write(chunk)
            t = pq.read_table(local, columns=COLS + ["parallax_over_error"])
            keep = pc.and_(pc.and_(pc.greater(t["parallax"], args.min_parallax),
                                   pc.greater(t["parallax_over_error"], 10)),
                           pc.less(t["phot_g_mean_mag"], args.max_mag))
            t = t.filter(pc.fill_null(keep, False)).select(COLS)
            for row in zip(*[t[c].to_pylist() for c in COLS]):
                w.writerow(["" if v is None else v for v in row])
            total += t.num_rows
            print(f"{local.name}: kept {t.num_rows} stars")
    print("saved", out, f"({total} stars)")


# ---------------------------------------------------------------- maths
def load_stars(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    ids = np.array([r["source_id"] for r in rows])
    num = {c: np.array([float(r[c]) if r[c] not in ("", "null") else np.nan for r in rows])
           for c in COLS[1:]}
    ok = ~np.isnan(num["pmra"]) & ~np.isnan(num["parallax"])
    return ids[ok], {c: v[ok] for c, v in num.items()}


def unit(ra, dec):
    ra, dec = np.radians(ra), np.radians(dec)
    return np.column_stack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)])


def pairs(s, dec_shift=0.0):
    """Return index arrays (i, j) and separation in arcsec for pairs passing all tests.

    dec_shift moves the second copy of the sky. With a shift no pair can be real,
    so the count is the number of chance pairs to expect.
    """
    a = unit(s["ra"], s["dec"])
    b = unit(s["ra"], s["dec"] + dec_shift)
    chord = 2 * np.sin(MAX_SEP_ARCSEC * ARCSEC / 2)
    hits = cKDTree(a).query_ball_tree(cKDTree(b), chord)
    i = np.repeat(np.arange(len(hits)), [len(h) for h in hits])
    j = np.fromiter((x for h in hits for x in h), dtype=int, count=len(i))
    keep = i < j if dec_shift == 0 else i != j
    i, j = i[keep], j[keep]
    theta = 2 * np.arcsin(np.clip(np.linalg.norm(a[i] - b[j], axis=1) / 2, 0, 1)) / ARCSEC

    plx = np.minimum(s["parallax"][i], s["parallax"][j])
    sep_au = theta * 1000 / plx
    dplx = np.abs(s["parallax"][i] - s["parallax"][j])
    splx = np.hypot(s["parallax_error"][i], s["parallax_error"][j])
    dmu = np.hypot(s["pmra"][i] - s["pmra"][j], s["pmdec"][i] - s["pmdec"][j])
    smu = np.sqrt(s["pmra_error"][i] ** 2 + s["pmra_error"][j] ** 2
                  + s["pmdec_error"][i] ** 2 + s["pmdec_error"][j] ** 2)
    dmu_orbit = 0.21095 * plx ** 1.5 / np.sqrt(np.maximum(theta, 1e-6))
    ok = ((theta >= MIN_SEP_ARCSEC) & (sep_au <= MAX_SEP_AU)
          & (dplx <= 3 * splx) & (dmu <= dmu_orbit + 2 * smu))
    return i[ok], j[ok], theta[ok]


def position_angle(ra1, dec1, ra2, dec2):
    ra1, dec1, ra2, dec2 = map(np.radians, (ra1, dec1, ra2, dec2))
    y = np.sin(ra2 - ra1) * np.cos(dec2)
    x = np.cos(dec1) * np.sin(dec2) - np.sin(dec1) * np.cos(dec2) * np.cos(ra2 - ra1)
    return np.degrees(np.arctan2(y, x)) % 360


# ---------------------------------------------------------------- WDS
def load_wds(path, col=112):
    """Read precise positions from a WDS summary file (col 112) or the supplement (col 118)."""
    ra, dec = [], []
    with open(path, encoding="latin-1") as f:
        for line in f:
            c = line[col:col + 18]
            try:
                r = (int(c[0:2]) + int(c[2:4]) / 60 + float(c[4:9]) / 3600) * 15
                d = int(c[10:12]) + int(c[12:14]) / 60 + float(c[14:18]) / 3600
            except ValueError:
                continue
            ra.append(r)
            dec.append(-d if c[9] == "-" else d)
    return np.array(ra), np.array(dec)


def near_known(s, idx, wds_tree, radius_arcsec):
    d, _ = wds_tree.query(unit(s["ra"][idx], s["dec"][idx]))
    return d <= 2 * np.sin(radius_arcsec * ARCSEC / 2)


# ---------------------------------------------------------------- find
def find(args):
    ids, s = load_stars(args.stars)
    print(len(ids), "stars loaded")
    i, j, theta = pairs(s)
    _, _, chance = pairs(s, dec_shift=0.5)
    print(f"{len(i)} pairs pass the tests. Expected by chance: about {len(chance)}")

    known = np.zeros(len(i), dtype=bool)
    for path in args.known or []:
        ra, dec = load_wds(path)
        tree = cKDTree(unit(ra, dec))
        hit = near_known(s, i, tree, args.match) | near_known(s, j, tree, args.match)
        print(f"{path}: {len(ra)} known systems, {hit.sum()} of our pairs already listed")
        known |= hit
    if not args.known:
        print("No catalogue given with --known, so nothing was removed as already known.")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["primary_id", "secondary_id", "ra", "dec", "sep_arcsec", "pa_deg",
                    "g_primary", "g_secondary", "parallax_mas", "distance_pc",
                    "sep_au", "ruwe_max", "already_known", "ra2", "dec2"])
        order = np.argsort(np.minimum(s["phot_g_mean_mag"][i], s["phot_g_mean_mag"][j]))
        for k in order:
            p, q = (i[k], j[k]) if s["phot_g_mean_mag"][i[k]] <= s["phot_g_mean_mag"][j[k]] else (j[k], i[k])
            plx = (s["parallax"][p] + s["parallax"][q]) / 2
            w.writerow([ids[p], ids[q], f"{s['ra'][p]:.6f}", f"{s['dec'][p]:.6f}",
                        f"{theta[k]:.2f}",
                        f"{position_angle(s['ra'][p], s['dec'][p], s['ra'][q], s['dec'][q]):.1f}",
                        f"{s['phot_g_mean_mag'][p]:.2f}", f"{s['phot_g_mean_mag'][q]:.2f}",
                        f"{plx:.3f}", f"{1000 / plx:.1f}", f"{theta[k] * 1000 / plx:.0f}",
                        f"{np.nan_to_num(np.fmax(s["ruwe"][p], s["ruwe"][q]), nan=-1):.2f}",
                        "yes" if known[k] else "no",
                        f"{s['ra'][q]:.6f}", f"{s['dec'][q]:.6f}"])
    print(f"{(~known).sum()} new candidates, {known.sum()} already known. Saved {out}")


# ---------------------------------------------------------------- check
SIMBAD = "https://simbad.cfa.harvard.edu/simbad/sim-tap/sync"
DOUBLE_TYPES = {"**", "SB*", "EB*", "El*"}


def simbad_cone(points, radius_arcsec=3.0):
    """Ask SIMBAD what it knows within radius of each (ra, dec). Returns one list per point."""
    import requests

    out = [[] for _ in points]
    for start in range(0, len(points), 40):
        batch = points[start:start + 40]
        where = " OR ".join(
            f"CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', {ra}, {dec}, {radius_arcsec / 3600})) = 1"
            for ra, dec in batch)
        adql = ("SELECT b.main_id, b.otype, b.ra, b.dec, i.ids FROM basic AS b "
                f"JOIN ids AS i ON i.oidref = b.oid WHERE {where}")
        for attempt in range(3):
            r = requests.post(SIMBAD, data={"REQUEST": "doQuery", "LANG": "ADQL",
                                            "FORMAT": "csv", "QUERY": adql}, timeout=180)
            if r.ok and r.text.startswith("main_id"):
                break
            time.sleep(5)
        else:
            sys.exit(f"SIMBAD did not answer: {r.status_code} {r.text[:200]}")
        for row in csv.DictReader(io.StringIO(r.text)):
            if not row["ra"]:
                continue
            v = unit(np.array([float(row["ra"])]), np.array([float(row["dec"])]))[0]
            for n, (ra, dec) in enumerate(batch):
                u = unit(np.array([ra]), np.array([dec]))[0]
                if np.linalg.norm(u - v) <= radius_arcsec * ARCSEC:
                    out[start + n].append(row)
        time.sleep(1)
    return out


def load_elbadry(path):
    """Positions of both stars of every pair in El-Badry, Rix & Heintz (2021)."""
    from astropy.io import fits

    with fits.open(path, memmap=True) as hdul:
        d = hdul[1].data
        return (np.array(d["ra1"], dtype=float), np.array(d["dec1"], dtype=float),
                np.array(d["ra2"], dtype=float), np.array(d["dec2"], dtype=float))


def cluster_neighbours(stars_path, ra, dec, plx, pmra, pmdec):
    """Count stars that travel with each candidate: within 5 parsec and 5 km/s.

    A real double star has few such neighbours. A cluster member has many.
    Same idea as El-Badry et al. (2021), who drop pairs with more than 30.
    """
    _, s = load_stars(stars_path)
    xyz = unit(s["ra"], s["dec"]) * (1000 / s["parallax"])[:, None]      # parsec
    tree = cKDTree(xyz)
    me = unit(ra, dec) * (1000 / plx)[:, None]
    out = []
    for k, near in enumerate(tree.query_ball_point(me, 5.0)):
        near = np.array(near, dtype=int)
        dmu = np.hypot(s["pmra"][near] - pmra[k], s["pmdec"][near] - pmdec[k])
        out.append(int((dmu * 4.74 / plx[k] <= 5.0).sum()) - 2)          # minus the pair itself
    return np.maximum(out, 0)


def check(args):
    """Second round on the candidates: WDS supplement, SIMBAD, El-Badry 2021 and clusters."""
    with open(args.candidates, newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["already_known"] == "no"]
    print(len(rows), "candidates to check")
    a = unit(np.array([float(r["ra"]) for r in rows]), np.array([float(r["dec"]) for r in rows]))
    b = unit(np.array([float(r["ra2"]) for r in rows]), np.array([float(r["dec2"]) for r in rows]))
    chord = 2 * np.sin(args.match * ARCSEC / 2)

    if args.wdss:
        ra, dec = load_wds(args.wdss, col=118)
        tree = cKDTree(unit(ra, dec))
        in_a, in_b = tree.query(a)[0] <= chord, tree.query(b)[0] <= chord
        print(f"supplement: {len(ra)} star positions read")
    else:
        in_a = in_b = np.zeros(len(rows), dtype=bool)

    in_eb = np.zeros(len(rows), dtype=bool)
    if args.elbadry:
        r1, d1, r2, d2 = load_elbadry(args.elbadry)
        t1, t2 = cKDTree(unit(r1, d1)), cKDTree(unit(r2, d2))
        for x, y in ((a, b), (b, a)):                 # either star may be their "star 1"
            da, ia = t1.query(x)
            db, ib = t2.query(y)
            in_eb |= (da <= chord) & (db <= chord) & (ia == ib)
        print(f"El-Badry 2021: {len(r1)} pairs read")

    crowd = np.zeros(len(rows), dtype=int)
    if args.stars:
        _, s = load_stars(args.stars)
        ids, _ = load_stars(args.stars)
        pos = {i: k for k, i in enumerate(ids)}
        idx = np.array([pos[r["primary_id"]] for r in rows])
        crowd = cluster_neighbours(args.stars, s["ra"][idx], s["dec"][idx], s["parallax"][idx],
                                   s["pmra"][idx], s["pmdec"][idx])

    pts = [(float(r["ra"]), float(r["dec"])) for r in rows] + [(float(r["ra2"]), float(r["dec2"])) for r in rows]
    sim = simbad_cone(pts)
    n = len(rows)

    def describe(hits):
        if not hits:
            return "", False
        dbl = any(h["otype"] in DOUBLE_TYPES or "WDS " in h["ids"] or "** " in h["ids"] for h in hits)
        return "; ".join(f"{' '.join(h['main_id'].split())} ({h['otype']})" for h in hits), dbl

    out = Path(args.out)
    counts = {"new": 0, "in supplement": 0, "in El-Badry 2021": 0, "double in SIMBAD": 0,
              "cluster member": 0}
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        cols = list(rows[0].keys())
        w.writerow(cols + ["in_supplement", "in_elbadry2021", "travel_companions", "simbad_primary",
                           "simbad_secondary", "simbad_says_double", "verdict"])
        for k, r in enumerate(rows):
            # both stars in the supplement = the pair is listed. One star only = part of another pair.
            supp = "both" if in_a[k] and in_b[k] else "one" if in_a[k] or in_b[k] else "no"
            s1, d1 = describe(sim[k])
            s2, d2 = describe(sim[n + k])
            verdict = ("in supplement" if supp != "no"
                       else "in El-Badry 2021" if in_eb[k]
                       else "double in SIMBAD" if d1 or d2
                       else "cluster member" if crowd[k] > args.max_companions else "new")
            counts[verdict] += 1
            w.writerow([r[c] for c in cols] + [supp, "yes" if in_eb[k] else "no", crowd[k], s1, s2,
                                               "yes" if d1 or d2 else "no", verdict])
    print(counts)
    print("saved", out)


# ---------------------------------------------------------------- all
DOWNLOADS = {
    "data/wds.txt": "http://www.astro.gsu.edu/wds/Webtextfiles/wdsweb_summ2.txt",
    "data/wdss.txt": "http://www.astro.gsu.edu/wds/Supplement/wdss_summ.txt",
    "data/elbadry2021.fits.gz": "https://zenodo.org/api/records/4435257/files/all_columns_catalog.fits.gz/content",
}


def get_catalogues():
    import gzip
    import shutil
    import requests

    for path, url in DOWNLOADS.items():
        final = Path(path.removesuffix(".gz"))
        if final.exists():
            continue
        print("downloading", url)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with requests.get(url, stream=True, timeout=600, headers={"User-Agent": "Mozilla/5.0"}) as r:
            r.raise_for_status()
            with open(path, "wb") as o:
                for chunk in r.iter_content(1 << 20):
                    o.write(chunk)
        if path.endswith(".gz"):
            with gzip.open(path, "rb") as i, open(final, "wb") as o:
                shutil.copyfileobj(i, o, 1 << 24)
            Path(path).unlink()


def run_all(args):
    """Everything in one go: catalogues, Gaia files, search and all checks."""
    get_catalogues()
    ns = argparse.Namespace
    bulk(ns(regions=args.regions, min_parallax=2.0, max_mag=15.0, raw="data/raw", out="data/stars.csv"))
    find(ns(stars="data/stars.csv", known=["data/wds.txt"], match=10.0, out="data/candidates.csv"))
    check(ns(candidates="data/candidates.csv", wdss="data/wdss.txt", elbadry="data/elbadry2021.fits",
             stars="data/stars.csv", max_companions=5, match=3.0, out="data/shortlist.csv"))


# ---------------------------------------------------------------- selftest
def make_fake(n=20_000, planted=50):
    """Made-up stars. Star 2k+1 is planted as the companion of star 2k."""
    rng = np.random.default_rng(1)
    s = {
        "ra": rng.uniform(100, 110, n), "dec": rng.uniform(20, 30, n),
        "parallax": rng.uniform(2, 20, n), "parallax_error": np.full(n, 0.02),
        "pmra": rng.normal(0, 30, n), "pmra_error": np.full(n, 0.02),
        "pmdec": rng.normal(0, 30, n), "pmdec_error": np.full(n, 0.02),
        "phot_g_mean_mag": rng.uniform(6, 15, n), "ruwe": np.ones(n),
    }
    for k in range(planted):
        a, b = 2 * k, 2 * k + 1
        s["ra"][b] = s["ra"][a] + rng.uniform(5, 40) / 3600
        s["dec"][b] = s["dec"][a] + rng.uniform(5, 40) / 3600
        s["parallax"][a] = max(s["parallax"][a], 5)          # keeps the pair under MAX_SEP_AU
        s["parallax"][b] = s["parallax"][a] + rng.normal(0, 0.02)
        s["pmra"][b] = s["pmra"][a] + rng.normal(0, 0.02)
        s["pmdec"][b] = s["pmdec"][a] + rng.normal(0, 0.02)
    return s


def selftest(_args):
    planted = 50
    s = make_fake(planted=planted)
    i, j, _ = pairs(s)
    found = {(min(x, y), max(x, y)) for x, y in zip(i, j)}
    hits = sum((2 * k, 2 * k + 1) in found for k in range(planted))
    false = len(found) - hits
    _, _, chance = pairs(s, dec_shift=0.5)
    print(f"planted {planted}, recovered {hits}, false pairs {false}, chance estimate {len(chance)}")
    pa = position_angle(10, 0, 10, 1), position_angle(10, 0, 10.01, 0)
    print(f"position angle north {pa[0]:.1f} (want 0), east {pa[1]:.1f} (want 90)")
    ok = hits >= planted - 3 and false <= 2 and abs(pa[0]) < 0.1 and abs(pa[1] - 90) < 0.1
    print("SELFTEST", "PASSED" if ok else "FAILED")
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--ra", nargs=2, type=float, required=True, metavar=("MIN", "MAX"))
    f.add_argument("--dec", nargs=2, type=float, required=True, metavar=("MIN", "MAX"))
    f.add_argument("--table", default="gaiadr4.gaia_source")
    f.add_argument("--min-parallax", type=float, default=2.0, help="mas. 2 = within 500 parsec")
    f.add_argument("--max-mag", type=float, default=15.0)
    f.add_argument("--out", default="data/stars.csv")
    f.set_defaults(fn=fetch)
    b = sub.add_parser("bulk")
    b.add_argument("--regions", nargs="+", required=True, help="region names, for example 0010 0011")
    b.add_argument("--min-parallax", type=float, default=2.0)
    b.add_argument("--max-mag", type=float, default=15.0)
    b.add_argument("--raw", default="data/raw")
    b.add_argument("--out", default="data/stars.csv")
    b.set_defaults(fn=bulk)
    g = sub.add_parser("find")
    g.add_argument("--stars", default="data/stars.csv")
    g.add_argument("--known", nargs="*", help="WDS summary files to remove known pairs")
    g.add_argument("--match", type=float, default=10.0, help="arcsec to count as the same star")
    g.add_argument("--out", default="data/candidates.csv")
    g.set_defaults(fn=find)
    c = sub.add_parser("check")
    c.add_argument("--candidates", default="data/candidates.csv")
    c.add_argument("--wdss", help="WDS supplement summary file")
    c.add_argument("--elbadry", help="El-Badry 2021 catalogue, unzipped .fits")
    c.add_argument("--stars", help="stars.csv, switches on the cluster test")
    c.add_argument("--max-companions", type=int, default=5,
                   help="more stars than this travelling along = cluster member")
    c.add_argument("--match", type=float, default=3.0, help="arcsec to count as the same star")
    c.add_argument("--out", default="data/shortlist.csv")
    c.set_defaults(fn=check)
    al = sub.add_parser("all")
    al.add_argument("--regions", nargs="+", required=True)
    al.set_defaults(fn=run_all)
    t = sub.add_parser("selftest")
    t.set_defaults(fn=selftest)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
