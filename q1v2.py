"""PROTOCOL v1.5: H7 (map-fusion consistency, held-out crops) + re-run of main (H1-H3, E1) and H6 with the
corrected planner (fused belief, replanning every step). Resumable: finished crops are kept in
results/<exp>_partial.csv.
  python q1v2.py h7   [--workers N]
  python q1v2.py main [--workers N]      -> results/fused_runs.csv, then: python analyze_q1.py --tag fused
  python q1v2.py h6   [--workers N]
  python q1v2.py all  [--workers N]      h7, then main, then h6, each analysed
  python q1v2.py check                   timing-only check on one main-run crop (prints no outcomes)"""
import argparse, csv, json, os, random, shutil, subprocess, sys, time
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import stats

from sim import Graph, Robot, prior_dem, run
from run_q1 import CELL, PRIORS, RADII, STRATA, pairs, ruggedness, sampling_order
from h6 import prior_z, holm, boot_median, page_test, MODELS, SIZES
from fused import run_belief

CUT_KJ = 133.5


# ---------------------------------------------------------------- jobs (one crop each)
def _load(prod):
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float); rb = Robot()
    return z, rb, Graph(z, CELL, rb)


def job_h7(prod):
    z, rb, gt = _load(prod)
    P, _ = pairs(z, gt, 5, random.Random(prod))
    priors = {"none": prior_dem(z, CELL, None), "E8": prior_z(z, prod, "M0", 8),
              "E40": prior_z(z, prod, "M0", 40), "E40M1": prior_z(z, prod, "M1", 40)}
    graphs = {k: Graph(v, CELL, rb) for k, v in priors.items()}
    rows = []
    for pi, (s, g) in enumerate(P):
        o = run(gt, gt, s, g, CELL, None)
        for pn in priors:
            for belief in ("mixed", "fused"):
                for mode, k in (("steep_only", None), ("every5", 5), ("every1", 1)):
                    x = run_belief(gt, graphs[pn], z, priors[pn], s, g, CELL, 20, k, rb, belief)
                    rows.append(dict(product=prod, pair=pi, prior=pn, belief=belief, mode=mode, **x,
                                     oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"]))
    return prod, rows


def job_main(prod):
    z, rb, gt = _load(prod)
    P, _ = pairs(z, gt, 10, random.Random(prod))
    zs = {pc: prior_dem(z, CELL, pc) for pc in PRIORS}
    graphs = {pc: Graph(v, CELL, rb) for pc, v in zs.items()}
    rows = []
    for pi, (s, g) in enumerate(P):
        o = run(gt, gt, s, g, CELL, None)
        for pc in PRIORS:
            for R in RADII:
                x = run_belief(gt, graphs[pc], z, zs[pc], s, g, CELL, R, 1, rb, "fused")
                rows.append(dict(product=prod, pair=pi, start=s, goal=g, prior="none" if pc is None else pc, R=R,
                                 success=x["success"], dist_m=x["dist_m"], energy_kJ=x["energy_kJ"],
                                 replans=x["replans"], oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"]))
    return prod, rows


def job_h6(prod):
    z, rb, gt = _load(prod)
    P, _ = pairs(z, gt, 5, random.Random(prod))
    zs = {("none", None): prior_dem(z, CELL, None)}
    for m in MODELS:
        for c in SIZES:
            zs[(m, c)] = prior_z(z, prod, m, c)
    graphs = {k: Graph(v, CELL, rb) for k, v in zs.items()}
    rows = []
    for pi, (s, g) in enumerate(P):
        o = run(gt, gt, s, g, CELL, None)
        for (m, c), zp in zs.items():
            x = run_belief(gt, graphs[(m, c)], z, zp, s, g, CELL, 20, 1, rb, "fused")
            rows.append(dict(product=prod, pair=pi, model=m, c="none" if c is None else c, mode="fused_every1",
                             **x, oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"]))
    return prod, rows


JOBS = {"h7": job_h7, "main": job_main, "h6": job_h6}


# ---------------------------------------------------------------- crop lists
def used_products():
    used = set()
    for f in ("results/main_pairs_meta.csv", "results/h4_crops.csv", "results/crops_pilot.csv",
              "results/h5_pairs_meta.csv", "results/h6_pairs_meta.csv"):
        if os.path.exists(f):
            used |= {r["product"] for r in csv.DictReader(open(f))}
    return used


def _npairs(prod):
    z, rb, gt = _load(prod)
    return prod, len(pairs(z, gt, 5, random.Random(prod))[0])


def crops_for(exp, pool):
    if exp == "main":
        c = pd.read_csv("results/crops_main.csv")
        return list(c[c.selected.astype(str) == "True"]["product"])
    if exp == "h6":
        return list(pd.read_csv("results/h6_crops.csv")["product"])
    # h7: held-out, 20 per stratum, pre-pass for valid pairs
    used = used_products(); cand = []
    for prod in sampling_order("data/crops"):
        if prod in used or not os.path.exists(f"data/crops/{prod}.npz"):
            continue
        z = np.load(f"data/crops/{prod}.npz")["z"].astype(float); p90 = ruggedness(z)[0]
        cand.append((prod, next(n for n, lo, hi in STRATA if lo <= p90 < hi)))
    chosen, meta = [], []
    for st, _, _ in STRATA:
        lst = [p for p, s in cand if s == st]
        np_ = dict(pool.map(_npairs, lst[:40]))
        got = 0
        for p in lst[:40]:
            if got >= 20:
                break
            ok = np_[p] >= 5; meta.append(dict(product=p, stratum=st, n_pairs=np_[p], excluded=not ok))
            if ok:
                chosen.append((p, st)); got += 1
        if got < 20:
            raise SystemExit(f"only {got} usable {st} crops")
    pd.DataFrame(chosen, columns=["product", "stratum"]).to_csv("results/h7_crops.csv", index=False)
    pd.DataFrame(meta).to_csv("results/h7_pairs_meta.csv", index=False)
    return [p for p, _ in chosen]


# ---------------------------------------------------------------- runner
def run_exp(exp, workers):
    t0 = time.time(); part = f"results/{exp}_v2_partial.csv"
    with Pool(workers) as pool:
        crops = crops_for(exp, pool)
        done = set(pd.read_csv(part)["product"]) if os.path.exists(part) else set()
        todo = [p for p in crops if p not in done]
        print(f"[{exp}] {len(done)} crops done, {len(todo)} to run, {workers} workers", flush=True)
        for prod, rows in pool.imap_unordered(JOBS[exp], todo):
            pd.DataFrame(rows).to_csv(part, mode="a", header=not os.path.exists(part), index=False)
            done.add(prod)
            print(f"[{exp}] {len(done)}/{len(crops)} {prod} total {time.time() - t0:.0f}s", flush=True)
    r = pd.read_csv(part); r = r[r["product"].isin(crops)]
    if exp == "main":
        r.drop_duplicates(["product", "pair", "prior", "R"]).to_csv("results/fused_runs.csv", index=False)
        shutil.copy("results/crops_main.csv", "results/crops_fused.csv")
        subprocess.run([sys.executable, "analyze_q1.py", "--tag", "fused"], check=True)
    elif exp == "h6":
        r.drop_duplicates(["product", "pair", "model", "c"]).to_csv("results/h6v2_runs.csv", index=False)
        analyze_h6v2()
    else:
        r.drop_duplicates(["product", "pair", "prior", "belief", "mode"]).to_csv("results/h7_runs.csv", index=False)
        analyze_h7()


# ---------------------------------------------------------------- analyses
def _prep(r):
    r["thrash"] = (~r.success) | (r.dist_m > 2 * r.oracle_dist_m)
    r["x"] = np.where((r.oracle_energy_kJ >= CUT_KJ) & r.success, r.energy_kJ / r.oracle_energy_kJ - 1, np.nan)
    return r


def _wil(d):
    d = pd.Series(d).dropna()
    return float(stats.wilcoxon(d, zero_method="zsplit").pvalue) if (d != 0).any() else 1.0


def analyze_h7():
    r = _prep(pd.read_csv("results/h7_runs.csv")).merge(pd.read_csv("results/h7_crops.csv"), on="product")
    cm = r.groupby(["product", "stratum", "prior", "belief", "mode"]).agg(
        x=("x", "mean"), thrash=("thrash", "mean"), success=("success", "mean")).reset_index()
    tab = cm.groupby(["prior", "belief", "mode"]).agg(
        median_extra_energy_pct=("x", lambda v: 100 * np.nanmedian(v)), mean_thrash=("thrash", "mean"),
        mean_success=("success", "mean")).round(3)
    piv = lambda val: cm.pivot_table(index="product", columns=["prior", "belief", "mode"], values=val)
    px, pt = piv("x"), piv("thrash")
    tests = []
    d = pt[("none", "fused", "every1")] - pt[("none", "mixed", "every1")]
    tests.append(dict(test="H7a", comparison="no prior, every step: thrash fused - mixed", n=int(d.notna().sum()),
                      mean_diff=float(d.mean()), mean_fused=float(pt[("none", "fused", "every1")].mean()),
                      mean_mixed=float(pt[("none", "mixed", "every1")].mean()), p=_wil(d)))
    d = (px[("E40", "fused", "every1")] - px[("E40", "mixed", "every1")]).dropna()
    tests.append(dict(test="H7b", comparison="E40, every step: extra energy fused - mixed (pts)", n=int(len(d)),
                      median_diff=float(100 * d.median()), ci95=[100 * v for v in boot_median(d)],
                      frac_fused_better=float((d < 0).mean()), p=_wil(d)))
    d = (px[("E40", "fused", "every1")] - px[("E40", "fused", "steep_only")]).dropna()
    tests.append(dict(test="H7c", comparison="E40, fused: extra energy every step - steep-only (pts)", n=int(len(d)),
                      median_diff=float(100 * d.median()), ci95=[100 * v for v in boot_median(d)],
                      frac_every_step_better=float((d < 0).mean()), p=_wil(d)))
    for t, a in zip(tests, holm([t["p"] for t in tests])):
        t["p_holm"] = float(a)
    out = {"n_crops": int(r["product"].nunique()), "n_trips": int(len(r)), "tests": tests}
    json.dump(out, open("results/h7_analysis.json", "w"), indent=2)
    md = "## H7: map-fusion consistency (held-out crops)\n\n" + tab.to_markdown() + \
         "\n\n```\n" + json.dumps(out, indent=1) + "\n```\n"
    open("results/h7_analysis.md", "w", encoding="utf-8").write(md); print(md)


def analyze_h6v2():
    r = _prep(pd.read_csv("results/h6v2_runs.csv")).merge(pd.read_csv("results/h6_crops.csv"), on="product")
    r["cond"] = r.model + "_" + r.c.astype(str); r.loc[r.model == "none", "cond"] = "none"
    cm = r.groupby(["product", "stratum", "cond"]).agg(x=("x", "mean"), thrash=("thrash", "mean"),
                                                       success=("success", "mean")).reset_index()
    tab = cm.groupby(["stratum", "cond"]).agg(median_extra_energy_pct=("x", lambda v: 100 * np.nanmedian(v)),
                                              mean_thrash=("thrash", "mean"), mean_success=("success", "mean")).round(3)
    px = cm.pivot_table(index="product", columns="cond", values="x")
    tests = []
    for name, m in (("H6a", "M1"), ("H6b", "M2")):
        d = (px[f"{m}_8"] - px[f"{m}_40"]).dropna()
        tests.append(dict(test=name, comparison=f"{m}: c8 - c40 (pts), fused every step", n=int(len(d)),
                          median_diff=float(100 * d.median()), ci95=[100 * v for v in boot_median(d)],
                          frac_c8_better=float((d < 0).mean()), p=float(stats.wilcoxon(d).pvalue)))
    X = px[[f"M3_{s}" for s in SIZES]].dropna(); L, p = page_test(X.values)
    tests.append(dict(test="H6c", comparison="M3 trend over c (increasing), fused every step", n=int(len(X)), L=L,
                      medians_pct=[float(100 * X[c].median()) for c in X.columns], p=p))
    for t, a in zip(tests, holm([t["p"] for t in tests])):
        t["p_holm"] = float(a)
    best = {}
    for m in MODELS:
        for st in ("benign", "moderate", "rugged"):
            med = {s: float(100 * np.nanmedian(cm[(cm.cond == f"{m}_{s}") & (cm.stratum == st)].x)) for s in SIZES}
            best[f"{m}|{st}"] = dict(best=min(med, key=med.get), medians_pct=med,
                                     none_pct=float(100 * np.nanmedian(cm[(cm.cond == "none") & (cm.stratum == st)].x)))
    out = {"n_crops": int(r["product"].nunique()), "n_trips": int(len(r)), "tests": tests, "by_stratum": best}
    json.dump(out, open("results/h6v2_analysis.json", "w"), indent=2)
    md = "## H6 re-run with fused belief, replanning every step\n\n" + tab.to_markdown() + \
         "\n\n```\n" + json.dumps(out, indent=1) + "\n```\n"
    open("results/h6v2_analysis.md", "w", encoding="utf-8").write(md); print(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("exp", choices=["h7", "main", "h6", "all", "check", "analyze"])
    ap.add_argument("--workers", type=int, default=max(1, min(28, (os.cpu_count() or 4) - 4)))
    a = ap.parse_args()
    if a.exp == "check":
        prod = [r["product"] for r in csv.DictReader(open("results/main_pairs_meta.csv"))
                if r["excluded"] == "False" and r["stratum"] == "rugged"][0]
        for name, fn in JOBS.items():
            t = time.time(); _, rows = fn(prod)
            print(name, "trips", len(rows), "all finished" if all(x["success"] for x in rows) else
                  f"{sum(not x['success'] for x in rows)} not finished", f"{time.time() - t:.0f}s", flush=True)
        return
    if a.exp == "analyze":
        for f, fn in (("results/h7_runs.csv", analyze_h7), ("results/h6v2_runs.csv", analyze_h6v2)):
            if os.path.exists(f):
                fn()
        return
    for exp in (["h7", "main", "h6"] if a.exp == "all" else [a.exp]):
        done_flag = {"h7": "results/h7_analysis.json", "main": "results/fused_analysis.json",
                     "h6": "results/h6v2_analysis.json"}[exp]
        if os.path.exists(done_flag):
            print(f"[{exp}] already analysed, skipped", flush=True); continue
        run_exp(exp, a.workers)


if __name__ == "__main__":
    main()
