"""H4 confirmatory test on held-out crops (PROTOCOL.md addendum v1.2).
  python h4.py [--workers N]"""
import argparse, csv, json, os, random, time
from multiprocessing import Pool
import numpy as np
import pandas as pd
from scipy import stats
from sim import Graph, Robot, prior_dem, run
from run_q1 import CELL, pairs, select_crops

CUT_KJ = 133.5   # oracle-energy exclusion threshold carried over from the main run


def job(prod):
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float); rb = Robot()
    gt = Graph(z, CELL, rb)
    P, _ = pairs(z, gt, 5, random.Random(prod))
    if len(P) < 5:
        return prod, None
    graphs = {pc: Graph(prior_dem(z, CELL, pc), CELL, rb) for pc in (20, None)}
    rows = []
    for pi, (s, g) in enumerate(P):
        o = run(gt, gt, s, g, CELL, None)
        for pc, gp in graphs.items():
            for R in (20, 60):
                for mode, k in (("steep_only", None), ("every20m", 5)):
                    x = run(gt, gp, s, g, CELL, R, replan_every=k)
                    rows.append(dict(product=prod, pair=pi, prior="none" if pc is None else "20", R=R, mode=mode,
                                     success=x["success"], dist_m=x["dist_m"], energy_kJ=x["energy_kJ"],
                                     replans=x["replans"], oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"]))
    return prod, rows


def analyze():
    r = pd.read_csv("results/h4_runs.csv"); c = pd.read_csv("results/h4_crops.csv")
    r = r.merge(c[["product", "stratum"]], on="product")
    r["thrash"] = (~r.success) | (r.dist_m > 2 * r.oracle_dist_m)
    r["x"] = np.where((r.oracle_energy_kJ >= CUT_KJ) & r.success, r.energy_kJ / r.oracle_energy_kJ - 1, np.nan)
    cm = r.groupby(["product", "stratum", "prior", "R", "mode"]).agg(x=("x", "mean"), thrash=("thrash", "mean")).reset_index()
    out = {"n_crops": int(r["product"].nunique()), "n_trips": int(len(r))}
    tab = cm.groupby(["stratum", "prior", "R", "mode"]).agg(median_extra_energy_pct=("x", lambda v: 100 * np.nanmedian(v)),
                                                           mean_thrash_rate=("thrash", "mean")).round(3)
    piv = cm[cm.R == 20].pivot_table(index="product", columns=["prior", "mode"], values=["x", "thrash"])
    a = piv[("x", "none", "every20m")] - piv[("x", "none", "steep_only")]
    a = a.dropna()
    p_a = stats.wilcoxon(a, alternative="greater").pvalue
    b = piv[("thrash", "none", "every20m")] - piv[("thrash", "20", "every20m")]
    p_b = stats.wilcoxon(b, alternative="greater", zero_method="zsplit").pvalue
    ps = np.array([p_a, p_b]); o = np.argsort(ps); adj = np.empty(2)
    adj[o[0]] = min(1, 2 * ps[o[0]]); adj[o[1]] = min(1, max(adj[o[0]], ps[o[1]]))
    out["H4a"] = dict(median_diff_pct=float(100 * np.median(a)), p=float(p_a), p_holm=float(adj[0]), n=int(len(a)))
    out["H4b"] = dict(mean_thrash_none=float(piv[("thrash", "none", "every20m")].mean()),
                      mean_thrash_20m=float(piv[("thrash", "20", "every20m")].mean()), p=float(p_b), p_holm=float(adj[1]),
                      n=int(len(b)))
    json.dump(out, open("results/h4_analysis.json", "w"), indent=2)
    md = "## H4 (held-out crops)\n\n" + tab.to_markdown() + "\n\n```\n" + json.dumps(out, indent=1) + "\n```\n"
    open("results/h4_analysis.md", "w").write(md); print(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=min(12, max(1, (os.cpu_count() or 2) - 2)))
    ap.add_argument("--analyze_only", action="store_true")
    a = ap.parse_args()
    if a.analyze_only:
        return analyze()
    main_used = set(pd.read_csv("results/crops_main.csv").query("selected")["product"])
    main_used |= set(pd.read_csv("results/main_pairs_meta.csv")["product"])   # includes the excluded one
    allc = [c for c in select_crops("data/crops", 10 ** 6) if c["product"] not in main_used]
    queue = {s: [c for c in allc if c["stratum"] == s] for s in ("moderate", "rugged")}
    todo = [c for s in queue for c in queue[s][:20]]
    for s in queue:
        queue[s] = queue[s][20:]
    strat = {c["product"]: c["stratum"] for c in allc}
    rows, used = [], []
    t0 = time.time()
    with Pool(a.workers) as pool:
        while todo:
            batch, todo = todo, []
            for prod, rr in pool.imap_unordered(job, [c["product"] for c in batch]):
                if rr is None:
                    if queue[strat[prod]]:
                        todo.append(queue[strat[prod]].pop(0))
                    print("excluded", prod, flush=True); continue
                rows += rr; used.append(dict(product=prod, stratum=strat[prod]))
                print(f"[{len(used)}] {prod} {strat[prod]} {time.time() - t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv("results/h4_runs.csv", index=False)
    pd.DataFrame(used).to_csv("results/h4_crops.csv", index=False)
    analyze()


if __name__ == "__main__":
    main()
