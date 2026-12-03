"""PROTOCOL v1.6 robustness checks on the H7 crops (already used; robustness only, no new hypotheses).
  S1 fusion smoothing sigma in {10, 20, 80, 160 m, global offset only}; sigma=40 comes from h7_runs.csv
  S2 rolling resistance Crr in {0.06, 0.20} (literature range), mixed vs fused, every step and steep-only
  python sens_v16.py [--workers N]     resumable; writes results/sens_v16_runs.csv and sens_v16_analysis.md"""
import argparse, json, math, os, random, time
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import stats

from sim import Graph, Robot, prior_dem, run
from run_q1 import CELL, pairs
from h6 import prior_z, boot_median
from fused import run_belief

SIGMAS = [10.0, 20.0, 80.0, 160.0, math.inf]
CRRS = [0.06, 0.20]
PART = "results/sens_v16_partial.csv"


def job(prod):
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float)
    rows = []
    # S1: default physics
    rb = Robot(); gt = Graph(z, CELL, rb); P, _ = pairs(z, gt, 5, random.Random(prod))
    priors = {"none": prior_dem(z, CELL, None), "E40": prior_z(z, prod, "M0", 40), "E40M1": prior_z(z, prod, "M1", 40)}
    graphs = {k: Graph(v, CELL, rb) for k, v in priors.items()}
    for pi, (s, g) in enumerate(P):
        o = run(gt, gt, s, g, CELL, None)
        for pn in priors:
            for sg in SIGMAS:
                x = run_belief(gt, graphs[pn], z, priors[pn], s, g, CELL, 20, 1, rb, "fused", sigma_m=sg)
                rows.append(dict(product=prod, pair=pi, check="sigma", level=str(sg), prior=pn, belief="fused",
                                 mode="every1", **x, oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"]))
    # S2: Crr (pairs re-drawn exactly as before: pair validity does not depend on Crr except via feasibility,
    # which uses the slope limit only)
    for crr in CRRS:
        rb = Robot(crr=crr); gt = Graph(z, CELL, rb)
        gpr = {k: Graph(v, CELL, rb) for k, v in priors.items() if k in ("none", "E40")}
        for pi, (s, g) in enumerate(P):
            o = run(gt, gt, s, g, CELL, None)
            for pn in gpr:
                for belief in ("mixed", "fused"):
                    for mode, k in (("steep_only", None), ("every1", 1)):
                        x = run_belief(gt, gpr[pn], z, priors[pn], s, g, CELL, 20, k, rb, belief)
                        rows.append(dict(product=prod, pair=pi, check="crr", level=str(crr), prior=pn, belief=belief,
                                         mode=mode, **x, oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"]))
    return prod, rows


def _prep(r):
    r = r.copy()
    r["thrash"] = (~r.success) | (r.dist_m > 2 * r.oracle_dist_m)
    # ratio exclusion: 5th percentile of oracle energy within each (check, level) - same rule as the main protocol
    cut = r.drop_duplicates(["product", "pair", "check", "level"]).groupby(["check", "level"]).oracle_energy_kJ \
        .quantile(0.05).rename("cut")
    r = r.merge(cut, on=["check", "level"])
    r["x"] = np.where((r.oracle_energy_kJ >= r.cut) & r.success, r.energy_kJ / r.oracle_energy_kJ - 1, np.nan)
    return r


def analyze():
    r = pd.read_csv("results/sens_v16_runs.csv"); r["level"] = r["level"].astype(str)
    h7 = pd.read_csv("results/h7_runs.csv")
    base = h7[(h7.belief == "fused") & (h7["mode"] == "every1") & h7.prior.isin(["none", "E40", "E40M1"])].copy()
    base["check"] = "sigma"; base["level"] = "40.0"
    r = _prep(pd.concat([r, base], ignore_index=True))
    cm = r.groupby(["product", "check", "level", "prior", "belief", "mode"]).agg(
        x=("x", "mean"), thrash=("thrash", "mean"), success=("success", "mean")).reset_index()
    tab = cm.groupby(["check", "level", "prior", "belief", "mode"]).agg(
        median_extra_energy_pct=("x", lambda v: 100 * np.nanmedian(v)), mean_thrash=("thrash", "mean"),
        mean_success=("success", "mean")).round(3)
    out = {"sigma_vs_40": {}, "crr": {}}
    s = cm[cm.check == "sigma"].pivot_table(index="product", columns=["prior", "level"], values="x")
    for pn in ("none", "E40", "E40M1"):
        for lv in ("10.0", "20.0", "80.0", "160.0", "inf"):
            d = (s[(pn, lv)] - s[(pn, "40.0")]).dropna()
            out["sigma_vs_40"][f"{pn}|{lv}"] = dict(median_diff_pts=float(100 * d.median()),
                                                     ci95=[100 * v for v in boot_median(d)])
    c = cm[cm.check == "crr"].pivot_table(index="product", columns=["level", "prior", "belief", "mode"], values="x")
    t = cm[cm.check == "crr"].pivot_table(index="product", columns=["level", "prior", "belief", "mode"], values="thrash")
    for lv in ("0.06", "0.2"):
        d1 = (c[(lv, "E40", "fused", "every1")] - c[(lv, "E40", "mixed", "every1")]).dropna()
        d2 = (c[(lv, "E40", "fused", "every1")] - c[(lv, "E40", "fused", "steep_only")]).dropna()
        d3 = t[(lv, "none", "fused", "every1")] - t[(lv, "none", "mixed", "every1")]
        out["crr"][lv] = {
            "H7b_like_fused_minus_mixed_E40_pts": dict(median=float(100 * d1.median()), ci95=[100 * v for v in boot_median(d1)],
                                                       p=float(stats.wilcoxon(d1).pvalue)),
            "H7c_like_every1_minus_steep_fused_E40_pts": dict(median=float(100 * d2.median()), ci95=[100 * v for v in boot_median(d2)],
                                                              p=float(stats.wilcoxon(d2).pvalue)),
            "H7a_like_thrash_none_fused_minus_mixed": dict(mean=float(d3.mean()),
                                                           p=float(stats.wilcoxon(d3, zero_method="zsplit").pvalue) if (d3 != 0).any() else 1.0)}
    json.dump(out, open("results/sens_v16_analysis.json", "w"), indent=2)
    md = "## v1.6 robustness checks (H7 crops)\n\n" + tab.to_markdown() + "\n\n```\n" + json.dumps(out, indent=1) + "\n```\n"
    open("results/sens_v16_analysis.md", "w", encoding="utf-8").write(md); print(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=max(1, min(28, (os.cpu_count() or 4) - 4)))
    ap.add_argument("--analyze", action="store_true")
    a = ap.parse_args()
    if a.analyze:
        return analyze()
    crops = list(pd.read_csv("results/h7_crops.csv")["product"]); t0 = time.time()
    done = set(pd.read_csv(PART)["product"]) if os.path.exists(PART) else set()
    todo = [p for p in crops if p not in done]
    print(f"[sens] {len(done)} done, {len(todo)} to run, {a.workers} workers", flush=True)
    with Pool(a.workers) as pool:
        for prod, rows in pool.imap_unordered(job, todo):
            pd.DataFrame(rows).to_csv(PART, mode="a", header=not os.path.exists(PART), index=False)
            done.add(prod); print(f"[sens] {len(done)}/{len(crops)} {prod} total {time.time() - t0:.0f}s", flush=True)
    r = pd.read_csv(PART); r[r["product"].isin(crops)].to_csv("results/sens_v16_runs.csv", index=False)
    analyze()


if __name__ == "__main__":
    main()
