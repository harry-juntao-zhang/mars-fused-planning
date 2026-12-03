"""H6 (PROTOCOL.md addendum v1.4): does realistic prior-DEM error change the value of resolution?
  python h6.py [--workers N]   run (resumable: finished crops are kept in results/h6_runs_partial.csv) + analyse
  python h6.py --analyze       analyse only
  python h6.py --check N       timing-only code check on N main-run crops (prints no outcomes)"""
import argparse, csv, json, os, random, time, zlib
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import stats
from scipy.ndimage import gaussian_filter, zoom

from sim import Graph, Robot, prior_dem, run
from run_q1 import CELL, STRATA, pairs, ruggedness, sampling_order

CUT_KJ = 133.5
SIZES = (8, 20, 40, 100)
MODELS = ("M0", "M1", "M2", "M3")
N_PAIRS = 5
PER_STRATUM = 20
LONGWAVE_KERNEL_M = 100.0
PARTIAL = "results/h6_runs_partial.csv"


def seed(*parts):
    return zlib.crc32("|".join(map(str, parts)).encode())


def pebble(shape, c, sigma, rng):
    """Independent error per prior cell, bilinearly upsampled (same as the earlier noise runs)."""
    k = max(1, int(round(c / CELL))); H, W = shape
    e = rng.normal(0, sigma, size=(H // k, W // k))
    return zoom(e, (H / e.shape[0], W / e.shape[1]), order=1)[:H, :W]


def longwave(shape, sigma, rng):
    f = gaussian_filter(rng.normal(0, 1, size=shape), LONGWAVE_KERNEL_M / CELL, mode="reflect")
    return f * (sigma / f.std())


def prior_z(z, prod, model, c):
    if model == "M0":
        return prior_dem(z, CELL, c)
    rng = np.random.default_rng(seed(prod, model, c))
    if model == "M1":
        return prior_dem(z, CELL, c) + pebble(z.shape, c, 2.0, rng)
    if model == "M2":
        return prior_dem(z + longwave(z.shape, 2.0, rng), CELL, c)
    if model == "M3":
        return prior_dem(z, CELL, c) + pebble(z.shape, c, 0.15 * c, rng)
    raise ValueError(model)


def conditions():
    cs = []
    for mode, k in (("every20m", 5), ("steep_only", None)):
        cs.append(("none", None, mode, k))
        for m in MODELS:
            for c in SIZES:
                cs.append((m, c, mode, k))
    return cs


def used_products():
    used = set()
    for f in ("results/main_pairs_meta.csv", "results/h4_crops.csv", "results/crops_pilot.csv",
              "results/h5_pairs_meta.csv"):
        if os.path.exists(f):
            used |= {r["product"] for r in csv.DictReader(open(f))}
    return used


def eligible(crop_dir="data/crops"):
    used = used_products(); rows = []
    for prod in sampling_order(crop_dir):
        if prod in used or not os.path.exists(f"{crop_dir}/{prod}.npz"):
            continue
        z = np.load(f"{crop_dir}/{prod}.npz")["z"].astype(float)
        p90 = ruggedness(z)[0]
        rows.append((prod, next(n for n, lo, hi in STRATA if lo <= p90 < hi)))
    return rows


def n_valid_pairs(prod):
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float)
    P, _ = pairs(z, Graph(z, CELL, Robot()), N_PAIRS, random.Random(prod))
    return prod, len(P)


def job(prod):
    t0 = time.time()
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float); rb = Robot()
    gt = Graph(z, CELL, rb)
    P, _ = pairs(z, gt, N_PAIRS, random.Random(prod))
    graphs = {("none", None): Graph(prior_dem(z, CELL, None), CELL, rb)}
    for m in MODELS:
        for c in SIZES:
            graphs[(m, c)] = Graph(prior_z(z, prod, m, c), CELL, rb)
    rows = []
    for pi, (s, g) in enumerate(P):
        o = run(gt, gt, s, g, CELL, None)
        for m, c, mode, k in conditions():
            x = run(gt, graphs[(m, c)], s, g, CELL, 20, replan_every=k)
            rows.append(dict(product=prod, pair=pi, model=m, c="none" if c is None else c, mode=mode,
                             success=x["success"], dist_m=x["dist_m"], energy_kJ=x["energy_kJ"], replans=x["replans"],
                             oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"]))
    return prod, rows, time.time() - t0


def holm(ps):
    ps = np.asarray(ps, float); o = np.argsort(ps); m = len(ps); adj = np.empty(m); mx = 0
    for r, i in enumerate(o):
        mx = max(mx, min(1.0, (m - r) * ps[i])); adj[i] = mx
    return adj


def boot_median(v, n=10000, s=2026):
    v = np.asarray(v, float); rng = np.random.default_rng(s)
    b = np.median(rng.choice(v, (n, len(v))), axis=1)
    return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]


def page_test(X):
    """Page's L test for increasing trend across columns (crops as rows). Normal approximation."""
    X = np.asarray(X, float); n, k = X.shape
    R = np.apply_along_axis(stats.rankdata, 1, X)
    L = float((R.sum(axis=0) * np.arange(1, k + 1)).sum())
    mu = n * k * (k + 1) ** 2 / 4; var = n * k ** 2 * (k + 1) * (k ** 2 - 1) / 144
    return L, float(stats.norm.sf((L - mu) / np.sqrt(var)))


def analyze():
    r = pd.read_csv("results/h6_runs.csv"); c = pd.read_csv("results/h6_crops.csv")
    r = r.merge(c[["product", "stratum"]], on="product")
    r["thrash"] = (~r.success) | (r.dist_m > 2 * r.oracle_dist_m)
    r["x"] = np.where((r.oracle_energy_kJ >= CUT_KJ) & r.success, r.energy_kJ / r.oracle_energy_kJ - 1, np.nan)
    r["cond"] = r.model + "_" + r.c.astype(str)
    r.loc[r.model == "none", "cond"] = "none"
    cm = r.groupby(["product", "stratum", "cond", "mode"]).agg(
        x=("x", "mean"), thrash=("thrash", "mean"), success=("success", "mean")).reset_index()
    tab = cm.groupby(["mode", "stratum", "cond"]).agg(
        median_extra_energy_pct=("x", lambda v: 100 * np.nanmedian(v)), mean_thrash=("thrash", "mean"),
        mean_success=("success", "mean")).round(3)
    px = cm[cm["mode"] == "every20m"].pivot_table(index="product", columns="cond", values="x")
    out = {"n_crops": int(r["product"].nunique()), "n_trips": int(len(r)), "tests": []}
    for name, m in (("H6a", "M1"), ("H6b", "M2")):
        d = (px[f"{m}_8"] - px[f"{m}_40"]).dropna()
        out["tests"].append(dict(test=name, comparison=f"{m}: c8 - c40 (pct points)", n=int(len(d)),
                                 median_diff=float(100 * np.median(d)), ci95=[100 * v for v in boot_median(d)],
                                 frac_c8_better=float((d < 0).mean()), p=float(stats.wilcoxon(d).pvalue)))
    X = px[[f"M3_{s}" for s in SIZES]].dropna()
    L, p = page_test(X.values)
    out["tests"].append(dict(test="H6c", comparison="M3 trend over c=8,20,40,100 (increasing)", n=int(len(X)),
                             L=L, medians_pct=[float(100 * np.median(X[col])) for col in X.columns], p=p))
    for t, a in zip(out["tests"], holm([t["p"] for t in out["tests"]])):
        t["p_holm"] = float(a)
    out["best_c_by_model_and_stratum"] = {}
    prim = cm[cm["mode"] == "every20m"]
    for m in MODELS:
        for st in ("benign", "moderate", "rugged"):
            med = {s: float(100 * np.nanmedian(prim[(prim.cond == f"{m}_{s}") & (prim.stratum == st)].x)) for s in SIZES}
            out["best_c_by_model_and_stratum"][f"{m}|{st}"] = dict(best=min(med, key=med.get), medians_pct=med)
    json.dump(out, open("results/h6_analysis.json", "w"), indent=2)
    md = ("## H6: prior-DEM error models (held-out crops)\n\n" + tab.to_markdown() + "\n\n```\n" +
          json.dumps(out, indent=1) + "\n```\n")
    open("results/h6_analysis.md", "w", encoding="utf-8").write(md); print(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=min(20, max(1, (os.cpu_count() or 4) - 4)))
    ap.add_argument("--analyze", action="store_true")
    ap.add_argument("--check", type=int, default=0)
    a = ap.parse_args()
    if a.analyze:
        return analyze()
    if a.check:
        prods = [r["product"] for r in csv.DictReader(open("results/main_pairs_meta.csv"))
                 if r["excluded"] == "False" and r["stratum"] == "rugged"][:a.check]
        with Pool(min(a.workers, len(prods))) as pool:
            for prod, rows, dt in pool.imap_unordered(job, prods):
                print(prod, "trips", len(rows), "all finished" if all(x["success"] for x in rows)
                      else f"{sum(not x['success'] for x in rows)} not finished", f"{dt:.0f}s", flush=True)
        return
    t0 = time.time()
    cand = eligible()
    with Pool(a.workers) as pool:
        # pre-pass: pick 20 crops per stratum in sampling order, skipping those with < 5 valid pairs
        npairs = dict(pool.map(n_valid_pairs, [p for p, _ in cand]))
        chosen, meta = [], []
        for st in ("benign", "moderate", "rugged"):
            got = 0
            for p, s in cand:
                if s != st or got >= PER_STRATUM:
                    continue
                ok = npairs[p] >= N_PAIRS
                meta.append(dict(product=p, stratum=s, n_pairs=npairs[p], excluded=not ok))
                if ok:
                    chosen.append((p, s)); got += 1
            if got < PER_STRATUM:
                raise SystemExit(f"only {got} usable {st} crops; sample more with terrain.py")
        pd.DataFrame(chosen, columns=["product", "stratum"]).to_csv("results/h6_crops.csv", index=False)
        pd.DataFrame(meta).to_csv("results/h6_pairs_meta.csv", index=False)
        print(f"pre-pass done {time.time() - t0:.0f}s:", pd.DataFrame(meta).groupby("stratum").excluded.sum().to_dict(),
              "excluded", flush=True)
        done = set(pd.read_csv(PARTIAL)["product"]) if os.path.exists(PARTIAL) else set()
        todo = [p for p, _ in chosen if p not in done]
        print(f"{len(done)} crops already done, {len(todo)} to run, {a.workers} workers", flush=True)
        for prod, rows, dt in pool.imap_unordered(job, todo):
            pd.DataFrame(rows).to_csv(PARTIAL, mode="a", header=not os.path.exists(PARTIAL), index=False)
            done.add(prod)
            print(f"[{len(done)}/{len(chosen)}] {prod} {dt:.0f}s total {time.time() - t0:.0f}s", flush=True)
    r = pd.read_csv(PARTIAL)
    r = r[r["product"].isin([p for p, _ in chosen])].drop_duplicates(["product", "pair", "model", "c", "mode"])
    r.to_csv("results/h6_runs.csv", index=False)
    analyze()


if __name__ == "__main__":
    main()
