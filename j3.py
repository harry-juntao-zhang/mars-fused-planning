"""J3 (PROTOCOL v1.9): final confirmatory test on fresh crops with the final method
(registered CTX prior, S3 sensing, fused belief).
  python j3.py [--workers N]    resumable; results/j3_runs.csv, results/j3_analysis.md
  python j3.py --analyze"""
import argparse, json, os, random, time, zlib
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import stats

from sim import Graph, Robot, prior_dem, run
from run_q1 import CELL, pairs, ruggedness
from h6 import holm, boot_median, page_test
from sensing import run_sensed

CUT_KJ = 133.5
PART = "results/j3_partial.csv"
OCCL, SIGMA0, R = True, 0.1, 20


def job(prod):
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float); c = np.load(f"data/ctx/{prod}.npz")
    rb = Robot(); gt = Graph(z, CELL, rb); P, _ = pairs(z, gt, 5, random.Random(prod))
    priors = {"CTX": c["z_ctx"].astype(float), "none": prior_dem(z, CELL, None)}
    for s in (8, 20, 40, 100):
        priors[f"E{s}"] = prior_dem(z, CELL, s)
    graphs = {k: Graph(v, CELL, rb) for k, v in priors.items()}
    conds = [("CTX", b, m, k) for b in ("mixed", "fused") for m, k in (("every1", 1), ("steep_only", None))]
    conds += [("none", "fused", "steep_only", None), ("none", "fused", "every1", 1)]
    conds += [(f"E{s}", "fused", "steep_only", None) for s in (8, 20, 40, 100)]
    rows = []
    for pi, (s, g) in enumerate(P):
        o = run(gt, gt, s, g, CELL, None)
        for pn, b, m, k in conds:
            rng = np.random.default_rng(zlib.crc32(f"{prod}|{pi}|S3|{pn}|{b}|{m}".encode()))
            x = run_sensed(gt, graphs[pn], z, priors[pn], s, g, CELL, R, k, rb, b, OCCL, SIGMA0, rng)
            rows.append(dict(product=prod, pair=pi, prior=pn, belief=b, mode=m, **x,
                             oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"]))
    return prod, rows


def _wil(d):
    d = pd.Series(d).dropna()
    return float(stats.wilcoxon(d, zero_method="zsplit").pvalue) if (d != 0).any() else 1.0


def analyze():
    crops = pd.read_csv("results/j3_crops.csv")[["product", "stratum"]]
    crops["p90"] = [ruggedness(np.load(f"data/crops/{p}.npz")["z"].astype(float))[0] for p in crops["product"]]
    r = pd.read_csv("results/j3_runs.csv").merge(crops, on="product")
    r["thrash"] = (~r.success) | (r.dist_m > 2 * r.oracle_dist_m)
    r["x"] = np.where((r.oracle_energy_kJ >= CUT_KJ) & r.success, r.energy_kJ / r.oracle_energy_kJ - 1, np.nan)
    cm = r.groupby(["product", "stratum", "p90", "prior", "belief", "mode"]).agg(
        x=("x", "mean"), thrash=("thrash", "mean"), success=("success", "mean"), stops=("hazard_stops", "mean")).reset_index()
    tab = cm.groupby(["prior", "belief", "mode"]).agg(median_extra_energy_pct=("x", lambda v: 100 * np.nanmedian(v)),
                                                      mean_thrash=("thrash", "mean"), mean_success=("success", "mean"),
                                                      mean_hazard_stops=("stops", "mean")).round(3)
    tab_s = cm[(cm["mode"] == "steep_only") & (cm.belief == "fused")].groupby(["stratum", "prior"]).x \
        .agg(lambda v: 100 * np.nanmedian(v)).round(2)
    px = cm.pivot_table(index="product", columns=["prior", "belief", "mode"], values="x")
    p90 = cm.drop_duplicates("product").set_index("product")["p90"]
    T = []

    def diff(name, a, b):
        d = (px[a] - px[b]).dropna()
        T.append(dict(test=name, comparison=f"{'/'.join(a)} - {'/'.join(b)} (pts)", n=int(len(d)),
                      median_diff=float(100 * d.median()), ci95=[100 * v for v in boot_median(d)],
                      frac_negative=float((d < 0).mean()), p=_wil(d)))
    diff("F1", ("CTX", "fused", "every1"), ("CTX", "mixed", "every1"))
    diff("F2", ("CTX", "fused", "steep_only"), ("CTX", "mixed", "steep_only"))
    diff("F3", ("CTX", "fused", "steep_only"), ("none", "fused", "steep_only"))
    gap = (px[("none", "fused", "steep_only")] - px[("CTX", "fused", "steep_only")]).dropna()
    rho, p4 = stats.spearmanr(p90[gap.index], gap, alternative="greater")
    rng = np.random.default_rng(2026); idx = np.arange(len(gap))
    bs = [stats.spearmanr(p90[gap.index].values[i], gap.values[i])[0] for i in (rng.choice(idx, len(idx)) for _ in range(5000))]
    T.append(dict(test="F4", comparison="Spearman(p90 slope, none - CTX), fused steep-only", n=int(len(gap)),
                  rho=float(rho), ci95=[float(np.nanpercentile(bs, 2.5)), float(np.nanpercentile(bs, 97.5))], p=float(p4)))
    diff("F5", ("CTX", "fused", "every1"), ("CTX", "fused", "steep_only"))
    cols = [(f"E{s}", "fused", "steep_only") for s in (8, 20, 40, 100)] + [("none", "fused", "steep_only")]
    X = px[cols].dropna(); L, p6 = page_test(X.values)
    T.append(dict(test="F6", comparison="Page trend E8<E20<E40<E100<none, fused steep-only", n=int(len(X)), L=L,
                  medians_pct=[float(100 * X[c].median()) for c in cols], p=p6))
    for t, adj in zip(T, holm([t["p"] for t in T])):
        t["p_holm"] = float(adj)
    meta = pd.read_csv("results/j3_prep_log.csv")
    out = {"n_crops": int(r["product"].nunique()), "n_trips": int(len(r)), "tests": T,
           "prep_status": meta.groupby(["stratum", "status"]).size().unstack(fill_value=0).to_dict()}
    json.dump(out, open("results/j3_analysis.json", "w"), indent=2)
    md = ("## J3: final confirmatory test (fresh crops)\n\n" + tab.to_markdown() +
          "\n\nFused, steepness-only, median extra energy (%) by stratum:\n\n" + tab_s.to_frame().to_markdown() +
          "\n\n```\n" + json.dumps(out, indent=1) + "\n```\n")
    open("results/j3_analysis.md", "w", encoding="utf-8").write(md); print(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=max(1, min(28, (os.cpu_count() or 4) - 4)))
    ap.add_argument("--analyze", action="store_true"); a = ap.parse_args()
    if a.analyze:
        return analyze()
    crops = list(pd.read_csv("results/j3_crops.csv")["product"]); t0 = time.time()
    done = set(pd.read_csv(PART)["product"]) if os.path.exists(PART) else set()
    todo = [p for p in crops if p not in done]
    print(f"[j3] {len(done)} done, {len(todo)} to run, {a.workers} workers", flush=True)
    with Pool(a.workers) as pool:
        for prod, rows in pool.imap_unordered(job, todo):
            pd.DataFrame(rows).to_csv(PART, mode="a", header=not os.path.exists(PART), index=False)
            done.add(prod); print(f"[j3] {len(done)}/{len(crops)} {prod} total {time.time() - t0:.0f}s", flush=True)
    r = pd.read_csv(PART); r[r["product"].isin(crops)].to_csv("results/j3_runs.csv", index=False)
    analyze()


if __name__ == "__main__":
    main()
