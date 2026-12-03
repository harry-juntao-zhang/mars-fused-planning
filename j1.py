"""J1 (PROTOCOL v1.7): real CTX DTM priors. Needs data/ctx/<product>.npz from j1_prep.py.
  python j1.py [--workers N]     resumable; results/j1_runs.csv, results/j1_analysis.md
  python j1.py --analyze"""
import argparse, json, os, random, time
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import stats

from sim import Graph, Robot, prior_dem, run
from run_q1 import CELL, pairs
from h6 import prior_z, holm, boot_median
from fused import run_belief

CUT_KJ = 133.5
PART = "results/j1_partial.csv"


def job(prod):
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float); c = np.load(f"data/ctx/{prod}.npz")
    rb = Robot(); gt = Graph(z, CELL, rb); P, _ = pairs(z, gt, 5, random.Random(prod))
    priors = {"CTX": c["z_ctx"].astype(float), "CTXraw": c["z_ctx_raw"].astype(float),
              "E20": prior_z(z, prod, "M0", 20), "E20M3": prior_z(z, prod, "M3", 20), "none": prior_dem(z, CELL, None)}
    graphs = {k: Graph(v, CELL, rb) for k, v in priors.items()}
    rows = []
    for pi, (s, g) in enumerate(P):
        o = run(gt, gt, s, g, CELL, None)
        for pn in priors:
            for belief in ("mixed", "fused"):
                for mode, k in (("steep_only", None), ("every1", 1)):
                    x = run_belief(gt, graphs[pn], z, priors[pn], s, g, CELL, 20, k, rb, belief)
                    rows.append(dict(product=prod, pair=pi, prior=pn, belief=belief, mode=mode, **x,
                                     oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"]))
    return prod, rows


def _wil(d):
    d = pd.Series(d).dropna()
    return float(stats.wilcoxon(d, zero_method="zsplit").pvalue) if (d != 0).any() else 1.0


def analyze():
    r = pd.read_csv("results/j1_runs.csv").merge(pd.read_csv("results/j1_crops.csv")[["product", "stratum"]], on="product")
    r["thrash"] = (~r.success) | (r.dist_m > 2 * r.oracle_dist_m)
    r["x"] = np.where((r.oracle_energy_kJ >= CUT_KJ) & r.success, r.energy_kJ / r.oracle_energy_kJ - 1, np.nan)
    cm = r.groupby(["product", "stratum", "prior", "belief", "mode"]).agg(
        x=("x", "mean"), thrash=("thrash", "mean"), success=("success", "mean")).reset_index()
    tab = cm.groupby(["prior", "belief", "mode"]).agg(median_extra_energy_pct=("x", lambda v: 100 * np.nanmedian(v)),
                                                      mean_thrash=("thrash", "mean"), mean_success=("success", "mean")).round(3)
    tab_s = cm[(cm.belief == "fused") & (cm["mode"] == "every1")].groupby(["stratum", "prior"]).x \
        .agg(lambda v: 100 * np.nanmedian(v)).round(2)
    px = cm.pivot_table(index="product", columns=["prior", "belief", "mode"], values="x")
    tests = []
    for name, a, b in (("J1a", ("CTX", "fused", "every1"), ("CTX", "mixed", "every1")),
                       ("J1b", ("CTX", "fused", "every1"), ("none", "fused", "every1")),
                       ("J1c", ("CTX", "fused", "every1"), ("E20", "fused", "every1"))):
        d = (px[a] - px[b]).dropna()
        tests.append(dict(test=name, comparison=f"{'/'.join(a)} - {'/'.join(b)} (pts)", n=int(len(d)),
                          median_diff=float(100 * d.median()), ci95=[100 * v for v in boot_median(d)],
                          frac_negative=float((d < 0).mean()), p=_wil(d)))
    for t, adj in zip(tests, holm([t["p"] for t in tests])):
        t["p_holm"] = float(adj)
    meta = pd.read_csv("results/j1_prep_log.csv")
    ok = meta[meta.status == "ok"]
    out = {"n_crops": int(r["product"].nunique()), "n_trips": int(len(r)), "tests": tests,
           "registration": dict(median_abs_shift_m=float(np.median(np.hypot(ok.shift_south_m, ok.shift_east_m))),
                                median_r_nominal=float(ok.r_nominal.median()), median_r_registered=float(ok.r_registered.median()),
                                median_resid_std_m=float(ok.resid_std_m.median()),
                                excluded=meta.status.value_counts().to_dict())}
    q = cm[(cm.belief == "fused") & (cm["mode"] == "every1")].pivot_table(index="product", columns="prior", values="x")
    for other in ("E20M3", "CTXraw"):
        d = (q["CTX"] - q[other]).dropna()
        out[f"explore_CTX_minus_{other}_pts"] = dict(median=float(100 * d.median()), ci95=[100 * v for v in boot_median(d)])
    json.dump(out, open("results/j1_analysis.json", "w"), indent=2)
    md = ("## J1: real CTX priors\n\n" + tab.to_markdown() + "\n\nFused, every step, median extra energy (%) by stratum:\n\n"
          + tab_s.to_frame().to_markdown() + "\n\n```\n" + json.dumps(out, indent=1) + "\n```\n")
    open("results/j1_analysis.md", "w", encoding="utf-8").write(md); print(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=max(1, min(28, (os.cpu_count() or 4) - 4)))
    ap.add_argument("--analyze", action="store_true"); a = ap.parse_args()
    if a.analyze:
        return analyze()
    crops = list(pd.read_csv("results/j1_crops.csv")["product"]); t0 = time.time()
    done = set(pd.read_csv(PART)["product"]) if os.path.exists(PART) else set()
    todo = [p for p in crops if p not in done]
    print(f"[j1] {len(done)} done, {len(todo)} to run, {a.workers} workers", flush=True)
    with Pool(a.workers) as pool:
        for prod, rows in pool.imap_unordered(job, todo):
            pd.DataFrame(rows).to_csv(PART, mode="a", header=not os.path.exists(PART), index=False)
            done.add(prod); print(f"[j1] {len(done)}/{len(crops)} {prod} total {time.time() - t0:.0f}s", flush=True)
    r = pd.read_csv(PART); r[r["product"].isin(crops)].to_csv("results/j1_runs.csv", index=False)
    analyze()


if __name__ == "__main__":
    main()
