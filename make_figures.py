import json, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
A = json.load(open("results/main_analysis.json"))["extra_energy_pct_median_ci"]
levels = ["8", "20", "40", "100", "200", "none"]; xpos = [8, 20, 40, 100, 200, 600]
cols = {"benign": "#30d158", "moderate": "#ff9f0a", "rugged": "#ff3b30"}
fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
for st, c in cols.items():
    m = [A[f"{st}|40|{p}"]["median"] for p in levels]
    lo = [A[f"{st}|40|{p}"]["ci"][0] for p in levels]; hi = [A[f"{st}|40|{p}"]["ci"][1] for p in levels]
    ax[0].plot(xpos, m, "o-", color=c, label=f"{st} (n=20 crops)", lw=2)
    ax[0].fill_between(xpos, lo, hi, color=c, alpha=0.15)
ax[0].set_xscale("log"); ax[0].set_xticks(xpos); ax[0].set_xticklabels(["8", "20", "40", "100", "200", "no\nprior"])
ax[0].set_xlabel("prior DEM cell size (m)"); ax[0].set_ylabel("extra energy vs. full-knowledge plan (%)")
ax[0].set_title("Extra energy vs. prior map resolution (sensing radius 40 m)\nmedian over crops, 95% bootstrap CI")
ax[0].grid(alpha=.3); ax[0].legend()
runs = pd.read_csv("results/main_runs.csv"); crops = pd.read_csv("results/crops.csv")
runs["prior"] = runs["prior"].astype(str)
ok = runs[(runs.oracle_energy_kJ >= json.load(open("results/main_analysis.json"))["ratio_exclusion_cut_kJ"]) & runs.success]
ok = ok.assign(x=ok.energy_kJ / ok.oracle_energy_kJ - 1)
cm = ok[ok.R == 40].groupby(["product", "prior"]).x.mean().unstack()
gap = (cm["none"] - cm["8"]) * 100
d = crops.set_index("product").loc[gap.index]
for st, c in cols.items():
    m = d.stratum == st
    ax[1].scatter(d.p90_slope[m], gap[m], color=c, s=28, label=st)
H2 = json.load(open("results/main_analysis.json"))["tests"]["H2"]
ax[1].set_xlabel("terrain ruggedness: 90th-percentile slope (deg)"); ax[1].set_ylabel("extra energy, no prior minus 8 m prior (pct. points)")
ax[1].set_title(f"Coarse maps cost more on rugged terrain\nSpearman rho = {H2['rho']:.2f} [{H2['ci'][0]:.2f}, {H2['ci'][1]:.2f}], n = {H2['n']} crops")
ax[1].set_yscale("symlog", linthresh=5); ax[1].grid(alpha=.3); ax[1].legend()
plt.tight_layout(); plt.savefig("results/fig_main.png", dpi=150)
