"""J2 (PROTOCOL v1.8): realistic onboard sensing on the J1 crops.
  python j2.py [--workers N]   resumable; results/j2_runs.csv, results/j2_analysis.md
  python j2.py --analyze"""
import argparse, json, os, random, time, zlib
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import stats

from sim import Graph, Robot, prior_dem, run
from run_q1 import CELL, pairs
from h6 import holm, boot_median
from sensing import run_sensed

CUT_KJ = 133.5
PART = "results/j2_partial.csv"
SENSORS = {"S1": (True, 0.0), "S3": (True, 0.1), "S4": (True, 0.4)}


def job(prod):
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float); c = np.load(f"data/ctx/{prod}.npz")
    rb = Robot(); gt = Graph(z, CELL, rb); P, _ = pairs(z, gt, 5, random.Random(prod))
    priors = {"CTX": c["z_ctx"].astype(float), "none": prior_dem(z, CELL, None)}
    graphs = {k: Graph(v, CELL, rb) for k, v in priors.items()}
    conds = [(sn, pn, b, "every1", 1) for sn in SENSORS for pn in priors for b in ("mixed", "fused")]
    conds.append(("S3", "CTX", "fused", "steep_only", None))
    rows = []
    for pi, (s, g) in enumerate(P):
        o = run(gt, gt, s, g, CELL, None)
        for sn, pn, b, mode, k in conds:
            occl, s0 = SENSORS[sn]
            rng = np.random.default_rng(zlib.crc32(f"{prod}|{pi}|{sn}|{pn}|{b}|{mode}".encode()))
            x = run_sensed(gt, graphs[pn], z, priors[pn], s, g, CELL, 20, k, rb, b, occl, s0, rng)
            rows.append(dict(product=prod, pair=pi, sensor=sn, prior=pn, belief=b, mode=mode, **x,
                             oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"]))
    return prod, rows


def _wil(d):
    d = pd.Series(d).dropna()
    return float(stats.wilcoxon(d, zero_method="zsplit").pvalue) if (d != 0).any() else 1.0


def analyze():
    r = pd.read_csv("results/j2_runs.csv")
    j1 = pd.read_csv("results/j1_runs.csv"); j1 = j1[j1.prior.isin(["CTX", "none"])].copy(); j1["sensor"] = "S0"
    j1["hazard_stops"] = 0
    r = pd.concat([r, j1], ignore_index=True).merge(pd.read_csv("results/j1_crops.csv")[["product", "stratum"]], on="product")
    r["thrash"] = (~r.success) | (r.dist_m > 2 * r.oracle_dist_m)
    r["x"] = np.where((r.oracle_energy_kJ >= CUT_KJ) & r.success, r.energy_kJ / r.oracle_energy_kJ - 1, np.nan)
    cm = r.groupby(["product", "stratum", "sensor", "prior", "belief", "mode"]).agg(
        x=("x", "mean"), thrash=("thrash", "mean"), success=("success", "mean"), stops=("hazard_stops", "mean")).reset_index()
    tab = cm.groupby(["sensor", "prior", "belief", "mode"]).agg(
        median_extra_energy_pct=("x", lambda v: 100 * np.nanmedian(v)), mean_thrash=("thrash", "mean"),
        mean_success=("success", "mean"), mean_hazard_stops=("stops", "mean")).round(3)
    px = cm.pivot_table(index="product", columns=["sensor", "prior", "belief", "mode"], values="x")
    tests = []
    for name, a, b in (("J2a", ("S3", "CTX", "fused", "every1"), ("S3", "CTX", "mixed", "every1")),
                       ("J2b", ("S3", "CTX", "fused", "every1"), ("S3", "none", "fused", "every1")),
                       ("J2c", ("S3", "CTX", "fused", "every1"), ("S3", "CTX", "fused", "steep_only"))):
        d = (px[a] - px[b]).dropna()
        tests.append(dict(test=name, comparison=f"{'/'.join(a)} - {'/'.join(b)} (pts)", n=int(len(d)),
                          median_diff=float(100 * d.median()), ci95=[100 * v for v in boot_median(d)],
                          frac_negative=float((d < 0).mean()), p=_wil(d)))
    for t, adj in zip(tests, holm([t["p"] for t in tests])):
        t["p_holm"] = float(adj)
    out = {"n_crops": int(r["product"].nunique()), "n_trips_j2": int((r.sensor != "S0").sum()), "tests": tests}
    for sn in ("S0", "S1", "S3", "S4"):
        d = (px[(sn, "CTX", "fused", "every1")] - px[(sn, "CTX", "mixed", "every1")]).dropna()
        out[f"fusion_gain_{sn}_pts"] = dict(median=float(100 * d.median()), ci95=[100 * v for v in boot_median(d)])
    json.dump(out, open("results/j2_analysis.json", "w"), indent=2)
    md = "## J2: realistic onboard sensing\n\n" + tab.to_markdown() + "\n\n```\n" + json.dumps(out, indent=1) + "\n```\n"
    open("results/j2_analysis.md", "w", encoding="utf-8").write(md); print(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=max(1, min(28, (os.cpu_count() or 4) - 4)))
    ap.add_argument("--analyze", action="store_true"); a = ap.parse_args()
    if a.analyze:
        return analyze()
    crops = list(pd.read_csv("results/j1_crops.csv")["product"]); t0 = time.time()
    done = set(pd.read_csv(PART)["product"]) if os.path.exists(PART) else set()
    todo = [p for p in crops if p not in done]
    print(f"[j2] {len(done)} done, {len(todo)} to run, {a.workers} workers", flush=True)
    with Pool(a.workers) as pool:
        for prod, rows in pool.imap_unordered(job, todo):
            pd.DataFrame(rows).to_csv(PART, mode="a", header=not os.path.exists(PART), index=False)
            done.add(prod); print(f"[j2] {len(done)}/{len(crops)} {prod} total {time.time() - t0:.0f}s", flush=True)
    r = pd.read_csv(PART); r[r["product"].isin(crops)].to_csv("results/j2_runs.csv", index=False)
    analyze()


if __name__ == "__main__":
    main()
