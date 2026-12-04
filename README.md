# Consistent map fusion for energy-aware Mars rover planning

Code, pre-registration protocol and per-trip results for the paper
"[title to be added]" (J. Zhang, [year]). Data DOI: [10.5281/zenodo.24801843](https://doi.org/10.5281/zenodo.24801843).

## What is here

| Path | Contents |
|---|---|
| `PROTOCOL.md` | Pre-registration, versions v1.0–v1.9, each with its change log and recorded outcome. Read this first. |
| `sim.py` | Grid, energy model, Dijkstra planner, cell-wise ("mixed") belief. |
| `fused.py` | Fused elevation map and planner. |
| `sensing.py` | Occlusion + range-dependent noise sensor, hazard stops. |
| `catalog.py`, `terrain.py` | List public HiRISE DTMs; sample 1200 m crops (seeded). |
| `j1_prep.py`, `j3_prep.py` | Find, reproject and co-register USGS CTX DTMs to each crop. |
| `run_q1.py`, `h4.py`–`h6.py`, `q1v2.py`, `sens_v16.py`, `j1.py`–`j3.py` | One script per registered experiment (see PROTOCOL.md for which version each implements). |
| `explore_*.py` | Exploratory analyses (not confirmatory; labelled as such in PROTOCOL.md). |
| `analyze_q1.py`, `make_figures.py` | Analyses and early figures. |
| `paper/make_figs_final.py` | Figures in the paper. |
| `results/` | Per-trip CSVs (`*_runs.csv`), crop lists, CTX registration logs, analysis JSON/MD. |

Terrain crops (`data/crops/*.npz`) and registered CTX priors (`data/ctx/*.npz`) are in the
separate data archive (DOI above). Unzip it so that `data/` sits next to the scripts.

## Reproduce

```bash
pip install -r requirements.txt
# figures and statistics from the released results (minutes):
python j3.py --analyze
python paper/make_figs_final.py
# re-run the final confirmatory experiment from the released data (hours on 16+ cores):
python j3.py --workers 16
# rebuild everything from the public HiRISE/CTX archives (needs internet; days):
python catalog.py && python terrain.py && python j1_prep.py && python j3_prep.py
```

Run scripts from this folder. Random choices are seeded (sampling seed 2026; noise seeds from
`zlib.crc32` of crop, pair and condition). Results were produced with Python 3.12, numpy 2.x,
scipy 1.1x, pandas 2–3, rasterio 1.4–1.5.

## Main results (final test, 60 fresh crops)

| Test | Result |
|---|---|
| Fused vs cell-wise merge, replan every step | −6.3 pts extra energy, better on 60/60 crops |
| CTX prior vs none, rugged terrain | 21.0% → 10.7% extra energy |
| Replan every step vs when blocked | +0.5 pts, not significant |

See `results/j3_analysis.json` for all six registered tests.

## Data sources

HiRISE DTMs: NASA PDS / University of Arizona. CTX DTMs: USGS Astrogeology
(`mro_ctx_controlled_usgs_dtms` STAC collection). Both are public; cite them as in the paper.

## Licence and AI use

Code: MIT (see `LICENSE`). Results and protocol: CC BY 4.0.
Parts of the code were written with the help of an AI assistant (Claude, Anthropic); see the
paper's AI disclosure.

## Files added on 2026-12-04

| Path | Contents |
|---|---|
| `results/sens_v16_*` | Robustness checks (fusion correction length, rolling resistance), reported in Section 4.3 |
| `results/h4_*`, `results/h5_*`, `results/j1_analysis.*`, `results/j2_analysis.*` | Earlier experiment runs and analyses referred to in the protocol |
| `posthoc_offset_control.py`, `results/posthoc/offset_control_runs.csv` | Post-hoc mechanism check (constant offset, tilted offset, 20 m block-mean prior; not pre-registered) |
| `paper/make_figs_v3.py` | Figures of the submitted manuscript (vector PDF and TIFF) |
| `paper/build_refs.py` | Numbers the citations and builds the reference list |
