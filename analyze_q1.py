"""Analysis exactly as pre-registered in PROTOCOL.md.
  python analyze_q1.py --tag main"""
import argparse
import json
import os

import numpy as np
import pandas as pd
from scipy import stats

PRIOR_ORDER = ["8", "20", "40", "100", "200", "none"]   # finest -> no prior
RADII = [20, 40, 60]
STRATA = ["benign", "moderate", "rugged"]
rng = np.random.default_rng(0)


def boot_ci(x, f=np.median, n=10000):
    x = np.asarray(x); x = x[~np.isnan(x)]
    if len(x) == 0:
        return (np.nan, np.nan)
    b = [f(rng.choice(x, len(x), replace=True)) for _ in range(n)]
    return tuple(np.percentile(b, [2.5, 97.5]))


def holm(pvals):
    order = np.argsort(pvals); m = len(pvals); adj = np.empty(m); run = 0
    for rank, i in enumerate(order):
        run = max(run, (m - rank) * pvals[i]); adj[i] = min(1.0, run)
    return adj


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", default="main"); a = ap.parse_args()
    runs = pd.read_csv(f"results/{a.tag}_runs.csv")
    crops = pd.read_csv(f"results/crops_{a.tag}.csv" if os.path.exists(f"results/crops_{a.tag}.csv") else "results/crops.csv")
    runs["prior"] = runs["prior"].astype(str)
    runs = runs.merge(crops[["product", "stratum", "p90_slope"]], on="product")
    # ratio exclusion rule: oracle energy below the 5th percentile of all oracle energies
    pair_oracle = runs.drop_duplicates(["product", "pair"])["oracle_energy_kJ"]
    cut = np.percentile(pair_oracle, 5)
    runs["ratio_ok"] = runs["oracle_energy_kJ"] >= cut
    runs["extra_energy"] = runs["energy_kJ"] / runs["oracle_energy_kJ"] - 1
    runs["extra_dist"] = runs["dist_m"] / runs["oracle_dist_m"] - 1
    succ = runs.groupby(["prior", "R"])["success"].mean()
    ok = runs[runs["ratio_ok"] & runs["success"]]
    crop = ok.groupby(["product", "stratum", "p90_slope", "prior", "R"])[["extra_energy", "extra_dist", "replans"]].mean().reset_index()

    out = {"n_runs": int(len(runs)), "n_crops": int(runs["product"].nunique()),
           "n_pairs": int(runs.drop_duplicates(["product", "pair"]).shape[0]),
           "ratio_exclusion_cut_kJ": float(cut), "success_rate_min": float(succ.min())}
    lines = ["| stratum | R (m) | " + " | ".join(f"prior {p}" for p in PRIOR_ORDER) + " |",
             "|---|---|" + "---|" * len(PRIOR_ORDER)]
    table = {}
    for st in STRATA:
        for R in RADII:
            cells = []
            for p in PRIOR_ORDER:
                x = crop[(crop.stratum == st) & (crop.R == R) & (crop.prior == p)]["extra_energy"].values * 100
                med = np.median(x) if len(x) else np.nan
                lo, hi = boot_ci(x) if len(x) else (np.nan, np.nan)
                table[f"{st}|{R}|{p}"] = dict(median=med, ci=[lo, hi], n=len(x))
                cells.append(f"{med:.1f} [{lo:.1f}, {hi:.1f}]")
            lines.append(f"| {st} | {R} | " + " | ".join(cells) + " |")
    out["extra_energy_pct_median_ci"] = table

    tests = {}
    # H1: Page's trend test per stratum x R (crops = blocks, prior levels ordered finest -> none)
    h1p = []
    for st in STRATA:
        for R in RADII:
            w = crop[(crop.stratum == st) & (crop.R == R)].pivot(index="product", columns="prior", values="extra_energy")
            if not set(PRIOR_ORDER) <= set(w.columns):
                continue
            w = w[PRIOR_ORDER].dropna()
            if len(w) >= 3:
                res = stats.page_trend_test(w.values)
                tests[f"H1|{st}|R{R}"] = dict(L=float(res.statistic), p=float(res.pvalue), n=int(len(w)))
                if R == 40:
                    h1p.append(res.pvalue)
    # H1 family member: the R=40 test in the rugged stratum (pre-specified primary cell)
    h1_primary = tests.get("H1|rugged|R40", {}).get("p", np.nan)
    # H2: Spearman between ruggedness and gap (none - 8 m) at R=40
    w = crop[crop.R == 40].pivot(index=["product", "p90_slope"], columns="prior", values="extra_energy").dropna().reset_index()
    gap = w["none"] - w["8"]
    rho, p_h2 = stats.spearmanr(w["p90_slope"], gap, alternative="greater")
    bs = []
    for _ in range(10000):
        i = rng.integers(0, len(w), len(w))
        bs.append(stats.spearmanr(w["p90_slope"].values[i], gap.values[i])[0])
    tests["H2"] = dict(rho=float(rho), ci=list(np.percentile(bs, [2.5, 97.5])), p=float(p_h2), n=int(len(w)))
    # H3: effect A (none->20 m prior at R=20) vs effect B (R 20->60 with no prior), moderate+rugged
    sub = crop[crop.stratum.isin(["moderate", "rugged"])]
    piv = sub.pivot_table(index="product", columns=["prior", "R"], values="extra_energy").dropna()
    if len(piv) < 3:
        print("too few moderate/rugged crops for H3"); return
    A = piv[("none", 20)] - piv[("20", 20)]
    B = piv[("none", 20)] - piv[("none", 60)]
    w3 = stats.wilcoxon(A, B, alternative="greater")
    tests["H3"] = dict(median_A=float(np.median(A)), median_B=float(np.median(B)),
                       ci_A_minus_B=list(boot_ci((A - B).values)), p=float(w3.pvalue), n=int(len(A)))
    fam = [h1_primary, tests["H2"]["p"], tests["H3"]["p"]]
    adj = holm(np.array(fam))
    tests["holm_adjusted"] = dict(H1_rugged_R40=float(adj[0]), H2=float(adj[1]), H3=float(adj[2]))
    # E1: smallest prior cell size whose median is within 2 points of the 8 m prior (per stratum, R=40)
    e1 = {}
    for st in STRATA:
        base = table[f"{st}|40|8"]["median"]
        e1[st] = next((p for p in PRIOR_ORDER[1:] if table[f"{st}|40|{p}"]["median"] - base > 2.0), "none within all levels")
    tests["E1_first_level_more_than_2pts_worse_than_8m_R40"] = e1
    out["tests"] = tests
    os.makedirs("results", exist_ok=True)
    json.dump(out, open(f"results/{a.tag}_analysis.json", "w"), indent=2, default=float)
    md = f"## Extra energy vs. oracle (%), median [95% bootstrap CI] over crops — {a.tag}\n\n" + "\n".join(lines)
    md += "\n\n```\n" + json.dumps(tests, indent=1, default=float) + "\n```\n"
    md += f"\nRuns {out['n_runs']}, crops {out['n_crops']}, pairs {out['n_pairs']}; lowest success rate {out['success_rate_min']:.3f}; ratio exclusion below {cut:.1f} kJ.\n"
    open(f"results/{a.tag}_analysis.md", "w").write(md)
    print(md)


if __name__ == "__main__":
    main()
