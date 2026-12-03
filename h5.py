"""H5 (PROTOCOL.md addendum v1.3): does HOW the coarse prior is compressed matter?
E  = elevation average (main protocol), K = direction-aware cost average (Urmson-style),
EK / KE = hybrids (energy from first letter, feasibility from second).
  python h5.py [--workers N]     run + analyse
  python h5.py --analyze         analyse only
  python h5.py --check N         timing-only code check on N main-run crops (no outcomes printed)"""
import argparse, csv, json, math, os, random, time
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import stats

from sim import DIRS, Graph, Robot, prior_dem, run
from run_q1 import CELL, STRATA, pairs, ruggedness, sampling_order

CUT_KJ = 133.5
SIZES = (20, 40)
KINDS = ("E", "K", "EK", "KE")
N_PAIRS = 5
PER_STRATUM = 20
OK_FRAC = 0.5


class PriorGraph:
    """Duck-typed stand-in for sim.Graph: plan() only reads .ok[k] and .energy[k]."""

    def __init__(self, ok, energy):
        self.ok, self.energy = ok, energy


def block_stats(gt: Graph, k):
    """Per direction: block fraction of feasible true edges, block mean energy over feasible edges,
    both expanded back to the grid (piecewise constant)."""
    H, W = gt.H, gt.W
    oks, ens = [], []
    for d in range(len(DIRS)):
        ok = gt.ok[d]
        en = np.where(ok, gt.energy[d], 0.0)
        Hc, Wc = H // k, W // k
        okb = ok[:Hc * k, :Wc * k].reshape(Hc, k, Wc, k)
        enb = en[:Hc * k, :Wc * k].reshape(Hc, k, Wc, k)
        n_ok = okb.sum(axis=(1, 3))
        # border cells have no neighbour in some directions: count only edges that exist
        exists = ~np.isnan(gt.dz[d][:Hc * k, :Wc * k]).reshape(Hc, k, Wc, k)
        n_ex = exists.sum(axis=(1, 3))
        f_ok = np.where(n_ex > 0, n_ok / np.maximum(n_ex, 1), 0.0)
        mean_e = np.where(n_ok > 0, enb.sum(axis=(1, 3)) / np.maximum(n_ok, 1), 0.0)
        bok = (f_ok >= OK_FRAC) & (n_ok > 0)
        up_ok = np.kron(bok, np.ones((k, k), bool))
        up_en = np.kron(mean_e, np.ones((k, k)))
        full_ok = np.zeros((H, W), bool); full_en = np.zeros((H, W))
        full_ok[:Hc * k, :Wc * k] = up_ok; full_en[:Hc * k, :Wc * k] = up_en
        full_ok &= ~np.isnan(gt.dz[d])          # never allow a move off the map
        oks.append(full_ok); ens.append(full_en)
    return oks, ens


def make_priors(z, gt, rb):
    out = {"none": Graph(prior_dem(z, CELL, None), CELL, rb)}
    for c in SIZES:
        k = int(round(c / CELL))
        ge = Graph(prior_dem(z, CELL, c), CELL, rb)
        kok, ken = block_stats(gt, k)
        out[f"E{c}"] = ge
        out[f"K{c}"] = PriorGraph(kok, ken)
        out[f"EK{c}"] = PriorGraph(kok, ge.energy)      # energy from E, feasibility from K
        out[f"KE{c}"] = PriorGraph(ge.ok, ken)          # energy from K, feasibility from E
    return out


def conditions():
    """(prior, R, mode, replan_every)"""
    cs = []
    for R in (20, 40):
        cs.append(("none", R, "every20m", 5))
        for c in SIZES:
            for kd in KINDS:
                cs.append((f"{kd}{c}", R, "every20m", 5))
    for c in SIZES:
        for kd in ("E", "K"):
            cs.append((f"{kd}{c}", 20, "steep_only", None))
    return cs


def used_products():
    used = set()
    for f in ("results/main_pairs_meta.csv", "results/h4_crops.csv", "results/crops_pilot.csv"):
        if os.path.exists(f):
            used |= {r["product"] for r in csv.DictReader(open(f))}
    return used


def eligible(crop_dir="data/crops"):
    used = used_products()
    rows = []
    for prod in sampling_order(crop_dir):
        if prod in used or not os.path.exists(f"{crop_dir}/{prod}.npz"):
            continue
        z = np.load(f"{crop_dir}/{prod}.npz")["z"].astype(float)
        p90 = ruggedness(z)[0]
        st = next(n for n, lo, hi in STRATA if lo <= p90 < hi)
        if st in ("moderate", "rugged"):
            rows.append((prod, st, p90))
    return rows


def job(prod):
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float); rb = Robot()
    gt = Graph(z, CELL, rb)
    P, _ = pairs(z, gt, N_PAIRS, random.Random(prod))
    if len(P) < N_PAIRS:
        return prod, None, 0.0
    t0 = time.time()
    pri = make_priors(z, gt, rb)
    rows = []
    for pi, (s, g) in enumerate(P):
        o = run(gt, gt, s, g, CELL, None)
        for name, R, mode, k in conditions():
            x = run(gt, pri[name], s, g, CELL, R, replan_every=k)
            rows.append(dict(product=prod, pair=pi, prior=name, R=R, mode=mode, success=x["success"],
                             dist_m=x["dist_m"], energy_kJ=x["energy_kJ"], replans=x["replans"],
                             oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"]))
    return prod, rows, time.time() - t0


def holm(ps):
    ps = np.asarray(ps, float); o = np.argsort(ps); m = len(ps); adj = np.empty(m); run_max = 0
    for r, i in enumerate(o):
        run_max = max(run_max, min(1.0, (m - r) * ps[i])); adj[i] = run_max
    return adj


def boot_median(v, n=10000, seed=2026):
    v = np.asarray(v, float); rng = np.random.default_rng(seed)
    b = np.median(rng.choice(v, (n, len(v))), axis=1)
    return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]


def analyze():
    r = pd.read_csv("results/h5_runs.csv"); c = pd.read_csv("results/h5_crops.csv")
    r = r.merge(c[["product", "stratum"]], on="product")
    r["thrash"] = (~r.success) | (r.dist_m > 2 * r.oracle_dist_m)
    r["x"] = np.where((r.oracle_energy_kJ >= CUT_KJ) & r.success, r.energy_kJ / r.oracle_energy_kJ - 1, np.nan)
    cm = r.groupby(["product", "stratum", "prior", "R", "mode"]).agg(
        x=("x", "mean"), thrash=("thrash", "mean"), success=("success", "mean")).reset_index()
    tab = cm.groupby(["stratum", "prior", "R", "mode"]).agg(
        median_extra_energy_pct=("x", lambda v: 100 * np.nanmedian(v)),
        mean_thrash_rate=("thrash", "mean"), mean_success=("success", "mean")).round(3)
    prim = cm[(cm.R == 20) & (cm["mode"] == "every20m")]
    px = prim.pivot_table(index="product", columns="prior", values="x")
    pt = prim.pivot_table(index="product", columns="prior", values="thrash")
    out = {"n_crops": int(r["product"].nunique()), "n_trips": int(len(r))}
    tests = []
    for name, piv, col_k, col_e in (("H5a", px, "K40", "E40"), ("H5b", px, "K20", "E20"), ("H5c", pt, "K40", "E40")):
        d = (piv[col_k] - piv[col_e]).dropna()
        p = stats.wilcoxon(d, zero_method="zsplit" if name == "H5c" else "wilcox").pvalue if (d != 0).any() else 1.0
        scale = 1 if name == "H5c" else 100
        tests.append(dict(test=name, metric="thrash rate" if name == "H5c" else "extra energy (pct points)",
                          comparison=f"{col_k} - {col_e}", n=int(len(d)), median_diff=float(scale * np.median(d)),
                          mean_diff=float(scale * d.mean()), ci95_median=[scale * v for v in boot_median(d)],
                          frac_K_better=float((d < 0).mean()), p=float(p)))
    for t, a in zip(tests, holm([t["p"] for t in tests])):
        t["p_holm"] = float(a)
    out["tests"] = tests
    # exploratory 2x2 decomposition at c=40 (primary condition)
    out["decomp_c40_median_extra_pct"] = {k: float(100 * np.nanmedian(px[f"{k}40"])) for k in KINDS}
    out["decomp_c40_mean_thrash"] = {k: float(pt[f"{k}40"].mean()) for k in KINDS}
    out["none_median_extra_pct"] = float(100 * np.nanmedian(px["none"])); out["none_mean_thrash"] = float(pt["none"].mean())
    json.dump(out, open("results/h5_analysis.json", "w"), indent=2)
    md = "## H5: prior compression (held-out crops)\n\n" + tab.to_markdown() + "\n\n```\n" + json.dumps(out, indent=1) + "\n```\n"
    open("results/h5_analysis.md", "w", encoding="utf-8").write(md); print(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=min(12, max(1, (os.cpu_count() or 4) - 2)))
    ap.add_argument("--analyze", action="store_true")
    ap.add_argument("--check", type=int, default=0)
    a = ap.parse_args()
    if a.analyze:
        return analyze()
    if a.check:   # timing/code check on main-run crops only; prints no outcomes
        prods = [r["product"] for r in csv.DictReader(open("results/main_pairs_meta.csv"))
                 if r["excluded"] == "False" and r["stratum"] == "rugged"][:a.check]
        with Pool(min(a.workers, len(prods))) as pool:
            for prod, rows, dt in pool.imap_unordered(job, prods):
                print(prod, "trips", len(rows), "all finished" if all(x["success"] for x in rows)
                      else f"{sum(not x['success'] for x in rows)} not finished", f"{dt:.0f}s", flush=True)
        return
    cand = eligible()
    by = {"moderate": [p for p, s, _ in cand if s == "moderate"], "rugged": [p for p, s, _ in cand if s == "rugged"]}
    for s, v in by.items():
        if len(v) < PER_STRATUM:
            raise SystemExit(f"only {len(v)} eligible {s} crops; sample more with terrain.py")
    chosen, rows_all, meta = {}, [], []
    t0 = time.time()
    with Pool(a.workers) as pool:
        for s in ("moderate", "rugged"):
            queue = list(by[s]); got = 0
            while got < PER_STRATUM and queue:
                batch, queue = queue[:PER_STRATUM - got], queue[PER_STRATUM - got:]
                for prod, rows, dt in pool.imap(job, batch):        # sampling order kept
                    meta.append(dict(product=prod, stratum=s, excluded=rows is None))
                    if rows is None or got >= PER_STRATUM:
                        continue
                    got += 1; chosen[prod] = s; rows_all += rows
                    print(f"[{len(chosen)}] {prod} {s} {dt:.0f}s total {time.time() - t0:.0f}s", flush=True)
            if got < PER_STRATUM:
                raise SystemExit(f"ran out of {s} crops")
    pd.DataFrame([dict(product=p, stratum=s) for p, s in chosen.items()]).to_csv("results/h5_crops.csv", index=False)
    pd.DataFrame(meta).to_csv("results/h5_pairs_meta.csv", index=False)
    pd.DataFrame(rows_all).to_csv("results/h5_runs.csv", index=False)
    analyze()


if __name__ == "__main__":
    main()
