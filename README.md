# VDP double stars

A search for common proper motion pairs in Gaia DR4 that are not in the Washington Double Star Catalog (WDS). The code runs on a normal computer and uses public data only.

Result of 14 December 2026: nine pairs in Taurus and Aries that are in none of the lists checked. They are written up for the Journal of Double Star Observations.

## The nine pairs

| No. | Designation | PA (°) | Sep (″) | G A | G B |
|---|---|---|---|---|---|
| 1 | 03265+1656 | 257.3 | 5.96 | 10.69 | 14.88 |
| 2 | 03276+2507 | 93.2 | 3.89 | 12.09 | 13.07 |
| 3 | 03431+2113 | 68.9 | 13.57 | 14.30 | 14.99 |
| 4 | 03436+2546 | 139.6 | 60.00 | 8.61 | 12.27 |
| 5 | 03510+1540 | 195.5 | 29.72 | 11.53 | 13.37 |
| 6 | 03513+2020 | 56.0 | 4.71 | 12.42 | 12.66 |
| 7 | 03557+1223 | 227.6 | 53.01 | 13.09 | 14.06 |
| 8 | 03569+2459 | 57.6 | 16.43 | 12.23 | 14.20 |
| 9 | 04037+1401 | 105.1 | 43.97 | 12.30 | 14.49 |

The table with every measurement is `candidates/vdp-pairs-evidence.csv`. `candidates/vdp-pairs-readme.txt` explains each column.

## Run it

```
run.cmd 0010 0011 0012 0013
```

The numbers are Gaia DR4 bulk files (sky regions). All 2,813 names are in https://cdn.gea.esac.esa.int/Gaia/gdr4/GaiaSource/_data_file_sizes.txt. The first run builds its own Python environment in `.venv` and downloads three catalogues (3.4 GB in total) into `data/`. The result is `data/shortlist.csv`.

On Linux or macOS: `pip install -r requirements.txt` and then `python find_pairs.py all --regions 0010 0011 0012 0013`.

## The steps

`find_pairs.py` has these commands:

- `bulk` downloads the regions and keeps stars with parallax > 2 mas, parallax over error > 10 and G < 15.
- `find` pairs the stars up with the tests of El-Badry, Rix & Heintz (2021) and drops pairs in the WDS. The proper motion limit uses the constant 0.21095, which is stricter than the 0.44 of that paper.
- `check` drops pairs in the WDS supplement (WDSS), in SIMBAD, in the El-Badry (2021) list and in clusters.
- `selftest` plants 50 pairs among 20,000 made-up stars and checks that all are found and no false pair appears.

After that, in this order:

| Script | What it does |
|---|---|
| `deep_check.py` | VizieR catalogues of multiple stars and the Gaia DR3 values |
| `make_table.py` | table of the pairs that passed |
| `second_epoch.py` | positions in 2MASS, 17 to 20 years earlier |
| `make_evidence.py` | the evidence table; sets aside pairs that 2MASS shows as one source |
| `fetch_images.py` | Pan-STARRS1 images of each pair |
| `quality_checks.py` | chance alignment on 20 shifted copies, DR3 retest, proper motion ratio, velocity difference, minimum bound mass, space velocity angle, colour-magnitude diagram |
| `chance_per_pair.py` | per primary: how many other stars in the field pass the same tests |
| `referee_checks.py` | base rates of orbit-solution stars, error checks, the pairs removed by the radial velocity cut |
| `make_paper.py` | the paper as a Word file |
| `make_explainer.py` | a page that explains the finds for a beginner |

`live.py`, `view_selftest.py` and `view_template.html` drive a small progress window and are not needed for the result.

## Files in `candidates/`

- `vdp-pairs-evidence.csv`: the nine reported pairs.
- `vdp-pairs-followup.csv`: two closer pairs that 2MASS shows as one source.
- `quality-checks.csv`, `quality-chance.json`, `chance-per-pair.csv`, `referee-checks.json`, `second-epoch.csv`: the numbers behind the paper.
- `vdp-explainer.html`: the beginner page.
- `img/`: the images and the colour-magnitude diagram.

## Limits

- The search covers 4 of 2,813 files.
- About 0.45 chance pairs are expected among the 45 pairs wider than 5,000 au. That is about 1 in 100 for each of the five wide reported pairs.
- No pair has been measured by an observer.
- The search script was written with the AI assistant Claude (Anthropic).

## Data sources

Gaia DR4 and DR3 (ESA, DPAC), the Washington Double Star Catalog (U.S. Naval Observatory), SIMBAD and VizieR (CDS, Strasbourg), 2MASS, Pan-STARRS1.
