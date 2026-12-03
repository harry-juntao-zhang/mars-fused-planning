"""Final journal figures from J1/J2/J3 runs. python paper/make_figs_final.py (from q1/)."""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
CUT = 133.5; OUT = "paper/final/"; import os; os.makedirs(OUT, exist_ok=True)
BLUE, ORANGE, AQUA, YEL = "#257de0", "#f47230", "#00b894", "#f2a600"
GRID, T1, T2 = "#e6e6e6", "#191919", "#666666"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": T2, "axes.labelcolor": T1, "xtick.color": T2, "ytick.color": T2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "grid.linewidth": 0.6, "axes.axisbelow": True, "savefig.dpi": 300, "font.family": "DejaVu Sans"})
rng = np.random.default_rng(2026)

def boot(d, n=5000):
    d = np.asarray(d); d = d[~np.isnan(d)]
    m = [np.median(rng.choice(d, len(d))) for _ in range(n)]
    return np.median(d), np.percentile(m, 2.5), np.percentile(m, 97.5)

def crop_means(f, keys, crops):
    r = pd.read_csv(f"results/{f}_runs.csv").merge(pd.read_csv(f"results/{crops}_crops.csv")[["product", "stratum"]], on="product")
    r["x"] = np.where((r.oracle_energy_kJ >= CUT) & r.success, r.energy_kJ / r.oracle_energy_kJ - 1, np.nan)
    return r.groupby(["product", "stratum"] + keys).x.mean().reset_index()

# ---------- Fig 1: mechanism (illustrative 1-D profile) ----------
x = np.linspace(0, 200, 401); zt = 6 * np.sin(x / 22) + 0.03 * x
zp = zt + 3.0 + 1.2 * np.sin(x / 55)          # prior: offset + long-wave error
sensed = x <= 60; rover = 0
zmix = np.where(sensed, zt, zp)
corr = np.mean((zt - zp)[sensed]); zfus = np.where(sensed, zt, zp + corr)
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.6), sharey=True)
for a, zb, col, ttl in ((ax[0], zmix, ORANGE, "(a) Cell-wise merge"), (ax[1], zfus, BLUE, "(b) Fused map")):
    a.axvspan(0, 60, color="#f2f2f2", lw=0); a.text(30, 13.2, "sensed", ha="center", color=T2, fontsize=8)
    a.plot(x, zt, color=T2, lw=1, ls="--", label="true terrain"); a.plot(x, zb, color=col, lw=2, label="planner's belief")
    a.set_title(ttl, loc="left", fontsize=9, color=T1); a.set_xlabel("distance along route (m)")
    a.set_ylim(-9, 15)
ax[0].set_ylabel("elevation (m)")
ax[0].annotate("step: the climb back\nis hidden", xy=(60, (zt[sensed][-1] + zp[~sensed][0]) / 2), xytext=(95, -7.5),
               fontsize=8, color=T1, arrowprops=dict(arrowstyle="->", color=T2, lw=0.8))
ax[1].legend(frameon=False, fontsize=8, loc="lower right")
fig.text(0.99, 0.01, "Schematic, not data", ha="right", fontsize=7, color=T2)
fig.tight_layout(); fig.savefig(OUT + "fig1_mechanism.png"); plt.close(fig)

# ---------- Fig 2: fusion gain vs sensing quality ----------
j1 = crop_means("j1", ["prior", "belief", "mode"], "j1"); j1 = j1[(j1.prior == "CTX") & (j1["mode"] == "every1")]
j2 = crop_means("j2", ["sensor", "prior", "belief", "mode"], "j1"); j2 = j2[(j2.prior == "CTX") & (j2["mode"] == "every1")]
j3 = crop_means("j3", ["prior", "belief", "mode"], "j3"); 
rows = []
def gain(df, lab, grp):
    p = df.pivot_table(index="product", columns="belief", values="x"); d = 100 * (p["fused"] - p["mixed"])
    rows.append((lab, grp) + boot(d.values))
gain(j1, "S0 perfect", "J1"); 
for s, l in (("S1", "S1 occlusion"), ("S3", "S3 occl. + noise"), ("S4", "S4 occl. + 4× noise")):
    gain(j2[j2.sensor == s], l, "J2")
gain(j3[(j3.prior == "CTX") & (j3["mode"] == "every1")], "S3, fresh crops", "J3 final")
fig, ax = plt.subplots(figsize=(4.6, 2.9)); y = np.arange(len(rows))[::-1]
for yi, (lab, g, m, lo, hi) in zip(y, rows):
    c = BLUE if g != "J3 final" else ORANGE
    ax.plot([lo, hi], [yi, yi], color=c, lw=2, solid_capstyle="round"); ax.plot(m, yi, "o", ms=7, color=c, mec="white", mew=1.5)
    ax.text(hi - 0.4 if hi < -1 else hi + 0.4, yi + 0.28, f"{m:.1f}", fontsize=8, color=T1, ha="center")
ax.set_yticks(y); ax.set_yticklabels([f"{r[0]}  ({r[1]})" for r in rows], fontsize=8)
ax.axvline(0, color=T2, lw=0.8); ax.set_xlabel("fused − merge, extra energy (pts)\nmedian over crops, 95% bootstrap CI")
ax.grid(axis="y", visible=False)
fig.tight_layout(); fig.savefig(OUT + "fig2_fusion_gain.png"); plt.close(fig)
pd.DataFrame(rows, columns=["condition", "set", "median", "lo", "hi"]).to_csv(OUT + "fig2_data.csv", index=False)

# ---------- Fig 3: J3 extra energy by stratum, none vs CTX ----------
q = j3[(j3.belief == "fused") & (j3["mode"] == "steep_only") & j3.prior.isin(["none", "CTX"])]
st = ["benign", "moderate", "rugged"]; fig, ax = plt.subplots(figsize=(4.2, 2.8)); w = 0.36; rec = []
for i, (pn, col, lab) in enumerate((("none", AQUA, "no prior"), ("CTX", BLUE, "CTX prior"))):
    for j, s in enumerate(st):
        m, lo, hi = boot(100 * q[(q.prior == pn) & (q.stratum == s)].x.values); rec.append((s, pn, m, lo, hi))
        xb = j + (i - 0.5) * (w + 0.03)
        ax.bar(xb, m, w, color=col, label=lab if j == 0 else None, edgecolor="white", linewidth=1)
        ax.errorbar(xb, m, [[m - lo], [hi - m]], color=T1, lw=0.8, capsize=0)
        ax.text(xb, hi + 0.6, f"{m:.1f}", ha="center", fontsize=8, color=T1)
ax.set_xticks(range(3)); ax.set_xticklabels(["benign\n(<8°)", "moderate\n(8–15°)", "rugged\n(≥15°)"])
ax.set_ylabel("extra energy (%)"); ax.legend(frameon=False, fontsize=8, loc="upper left"); ax.grid(axis="x", visible=False)
fig.tight_layout(); fig.savefig(OUT + "fig3_strata.png"); plt.close(fig)
pd.DataFrame(rec, columns=["stratum", "prior", "median", "lo", "hi"]).to_csv(OUT + "fig3_data.csv", index=False)

# ---------- Fig 4: prior resolution trend (F6) ----------
q = j3[(j3.belief == "fused") & (j3["mode"] == "steep_only")]
order = ["E8", "E20", "E40", "E100", "none"]; xl = ["8 m", "20 m", "40 m", "100 m", "no prior"]
fig, ax = plt.subplots(figsize=(4.4, 2.8)); rec = []
for s, col in zip(st, (AQUA, BLUE, ORANGE)):
    ms = [np.nanmedian(100 * q[(q.prior == p) & (q.stratum == s)].x) for p in order]
    ax.plot(range(5), ms, "-o", color=col, lw=2, ms=6, mec="white", mew=1.5, label=s)
    ax.text(4.12, ms[-1], s, va="center", fontsize=8, color=T1); rec += [(s, p, m) for p, m in zip(order, ms)]
ax.set_xticks(range(5)); ax.set_xticklabels(xl); ax.set_xlabel("prior cell size (block mean of true terrain)")
ax.set_ylabel("median extra energy (%)"); ax.set_xlim(-0.3, 4.9); ax.legend(frameon=False, fontsize=8, loc="upper left")
ax.grid(axis="x", visible=False)
fig.tight_layout(); fig.savefig(OUT + "fig4_resolution.png"); plt.close(fig)
pd.DataFrame(rec, columns=["stratum", "prior", "median"]).to_csv(OUT + "fig4_data.csv", index=False)
print(pd.read_csv(OUT + "fig2_data.csv").round(2)); print(pd.read_csv(OUT + "fig3_data.csv").round(1))
