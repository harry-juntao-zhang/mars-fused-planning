"""Submission figures (v3): vector PDF + 600 dpi TIFF + PNG preview, Liberation Sans (Arial metric-compatible),
Okabe-Ito colours. Run from q1/: python paper/make_figs_v3.py"""
import os
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
CUT = 133.5; OUT = "paper/final_v3/"; os.makedirs(OUT, exist_ok=True)
OI = dict(orange="#E69F00", sky="#56B4E9", green="#009E73", blue="#0072B2", verm="#D55E00", purple="#CC79A7", black="#000000")
T1, T2, GRID = "#000000", "#333333", "#DDDDDD"
plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 9, "pdf.fonttype": 42, "ps.fonttype": 42,
                     "axes.edgecolor": T2, "axes.labelcolor": T1, "xtick.color": T1, "ytick.color": T1,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "grid.linewidth": 0.5, "axes.axisbelow": True, "axes.unicode_minus": True})
rng = np.random.default_rng(2026)
def save(fig, name):
    fig.savefig(OUT + name + ".pdf"); fig.savefig(OUT + name + ".tif", dpi=600, pil_kwargs={"compression": "tiff_lzw"})
    fig.savefig(OUT + name + ".png", dpi=200); plt.close(fig)
def boot(d, n=5000):
    d = np.asarray(d); d = d[~np.isnan(d)]
    m = [np.median(rng.choice(d, len(d))) for _ in range(n)]
    return np.median(d), np.percentile(m, 2.5), np.percentile(m, 97.5)
def crop_means(f, keys, crops):
    r = pd.read_csv(f"results/{f}_runs.csv").merge(pd.read_csv(f"results/{crops}_crops.csv")[["product", "stratum"]], on="product")
    r["x"] = np.where((r.oracle_energy_kJ >= CUT) & r.success, r.energy_kJ / r.oracle_energy_kJ - 1, np.nan)
    return r.groupby(["product", "stratum"] + keys).x.mean().reset_index()

# ---- Fig 1: mechanism (schematic) ----
x = np.linspace(0, 200, 801)
zt = 5 * np.sin(x / 25) + 0.04 * x                      # true terrain
e = 3.0 + 2.2 * np.exp(-((x - 60) / 12) ** 2)           # prior error: constant 3 m + local bump at the exit
zp = zt + e
b, g = 60.0, 190.0; ib, ig = np.argmin(abs(x - b)), np.argmin(abs(x - g))
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.9), sharey=True)
for k, a in enumerate(ax):
    a.axvspan(0, b, color="#EEEEEE", lw=0); a.text(b / 2, -4.5, "sensed area", ha="center", fontsize=8, color=T2)
    a.plot(x, zt, color=T1, lw=1.2, ls="--", label="true terrain")
    a.set_xlabel("Distance along route (m)"); a.set_ylim(-8, 17); a.set_xlim(0, 200)
    a.plot([b, b], [-8, 17], color=T2, lw=0.6, ls=":")
    a.text(b + 2, -7.2, "exit $b$", fontsize=8); a.text(g - 2, -7.2, "goal $g$", fontsize=8, ha="right")
ax[0].plot(x[:ib + 1], zt[:ib + 1], color=OI["blue"], lw=2, label="measured heights")
ax[0].plot(x[ib:], zp[ib:], color=OI["verm"], lw=2, label="prior heights")
db, dg = zp[ib], zp[ig]
ax[0].annotate("", xy=(g + 4, dg), xytext=(g + 4, db), arrowprops=dict(arrowstyle="<->", color=OI["verm"], lw=1))
ax[0].annotate("", xy=(g + 8, zt[ig]), xytext=(g + 8, zt[ib]), arrowprops=dict(arrowstyle="<->", color=T1, lw=1))
ax[0].text(g + 1, (db + dg) / 2 + 2.2, "believed", fontsize=7, color=OI["verm"], ha="right")
ax[0].text(g + 1, (zt[ib] + zt[ig]) / 2 - 2.5, "true", fontsize=7, color=T1, ha="right")
ax[0].text(66, 1.0 - 6, "prior too high at exit:\nremaining climb looks small", fontsize=7.5, color=T1)
ax[0].set_title("(a) Cell-wise merge", loc="left", fontsize=9); ax[0].set_ylabel("Elevation (m)")
ax[0].legend(frameon=False, fontsize=7.5, loc="upper left", bbox_to_anchor=(0.0, 0.93))
corr = np.mean((zp - zt)[x <= b])                    # global-offset version of the fused correction
zf = np.where(x <= b, zt, zp - corr)
ax[1].plot(x, zf, color=OI["blue"], lw=2, label="fused surface")
ax[1].set_title("(b) Fused map", loc="left", fontsize=9)
ax[1].text(66, -5, "one surface: net climb does not\ndepend on where the route exits", fontsize=7.5, color=T1)
ax[1].legend(frameon=False, fontsize=7.5, loc="upper left", bbox_to_anchor=(0.0, 0.93))
fig.tight_layout(); save(fig, "fig1_mechanism")

# ---- Fig 2: fusion gain vs sensing ----
j1 = crop_means("j1", ["prior", "belief", "mode"], "j1"); j1 = j1[(j1.prior == "CTX") & (j1["mode"] == "every1")]
j2 = crop_means("j2", ["sensor", "prior", "belief", "mode"], "j1"); j2 = j2[(j2.prior == "CTX") & (j2["mode"] == "every1")]
j3 = crop_means("j3", ["prior", "belief", "mode"], "j3")
rows = []
def gain(df, lab, fin):
    p = df.pivot_table(index="product", columns="belief", values="x"); d = 100 * (p["fused"] - p["mixed"])
    rows.append((lab, fin) + boot(d.values))
gain(j1, "S0 perfect", False)
for s, l in (("S1", "S1 occlusion"), ("S3", "S2 occlusion + noise"), ("S4", "S3 occlusion + 4× noise")):
    gain(j2[j2.sensor == s], l, False)
gain(j3[(j3.prior == "CTX") & (j3["mode"] == "every1")], "S2, final test", True)
fig, ax = plt.subplots(figsize=(4.8, 2.9)); y = np.arange(len(rows))[::-1]
for yi, (lab, fin, m, lo, hi) in zip(y, rows):
    c = OI["verm"] if fin else OI["blue"]; mk = "D" if fin else "o"
    ax.plot([lo, hi], [yi, yi], color=c, lw=1.8); ax.plot(m, yi, mk, ms=6, color=c, mec="white", mew=1)
    ax.text(hi + 0.4 if hi < -1 else hi + 0.4, yi, f"−{abs(m):.1f}", fontsize=8, va="center")
ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows], fontsize=8)
ax.axhline(0.5, color=T2, lw=0.6); ax.axvline(0, color=T2, lw=0.8)
ax.set_xlabel("Fused − merge, extra energy (percentage points)"); ax.grid(axis="y", visible=False)
ax.set_xlim(-18.5, 1.5)
fig.tight_layout(); save(fig, "fig2_fusion_gain")
pd.DataFrame(rows, columns=["condition", "final", "median", "lo", "hi"]).to_csv(OUT + "fig2_data.csv", index=False)

# ---- Fig 3: strata, no prior vs CTX ----
q = j3[(j3.belief == "fused") & (j3["mode"] == "steep_only") & j3.prior.isin(["none", "CTX"])]
st = ["benign", "moderate", "rugged"]; fig, ax = plt.subplots(figsize=(4.4, 2.9)); w = 0.36; rec = []
for i, (pn, col, hatch, lab) in enumerate((("none", OI["orange"], "///", "No prior"), ("CTX", OI["blue"], "", "CTX prior"))):
    for j, s in enumerate(st):
        m, lo, hi = boot(100 * q[(q.prior == pn) & (q.stratum == s)].x.values); rec.append((s, pn, m, lo, hi))
        xb = j + (i - 0.5) * (w + 0.03)
        ax.bar(xb, m, w, color=col, hatch=hatch, edgecolor="white", lw=0.8, label=lab if j == 0 else None)
        ax.errorbar(xb, m, [[m - lo], [hi - m]], color=T1, lw=0.8, capsize=2)
        ax.text(xb, hi + 0.8, f"{m:.1f}", ha="center", fontsize=8)
ax.set_xticks(range(3)); ax.set_xticklabels(["Benign\n(<8°)", "Moderate\n(8–15°)", "Rugged\n(≥15°)"])
ax.set_ylabel("Extra energy (%)"); ax.legend(frameon=False, fontsize=8, loc="upper left"); ax.grid(axis="x", visible=False)
fig.tight_layout(); save(fig, "fig3_strata")
pd.DataFrame(rec, columns=["stratum", "prior", "median", "lo", "hi"]).to_csv(OUT + "fig3_data.csv", index=False)

# ---- Fig 4: resolution trend ----
q = j3[(j3.belief == "fused") & (j3["mode"] == "steep_only")]
order = ["E8", "E20", "E40", "E100"]; xs = [0, 1, 2, 3]; xn = 4.3
fig, ax = plt.subplots(figsize=(4.6, 2.9)); rec = []
for s, col, mk in zip(st, (OI["green"], OI["blue"], OI["verm"]), ("s", "o", "^")):
    ms = [np.nanmedian(100 * q[(q.prior == p) & (q.stratum == s)].x) for p in order]
    mn = np.nanmedian(100 * q[(q.prior == "none") & (q.stratum == s)].x)
    ax.plot(xs, ms, "-", marker=mk, color=col, lw=1.8, ms=6, mec="white", mew=0.8)
    ax.plot([xn], [mn], marker=mk, color=col, ms=6, mec="white", mew=0.8, ls="none")
    ax.text(xn + 0.15, mn, s.capitalize(), va="center", fontsize=8); rec += [(s, p, m) for p, m in zip(order + ["none"], ms + [mn])]
ax.axvline(3.65, color=T2, lw=0.6, ls=":")
ax.set_xticks(xs + [xn]); ax.set_xticklabels(["8", "20", "40", "100", "No\nprior"])
ax.set_xlabel("Prior cell size (m)"); ax.set_ylabel("Median extra energy (%)"); ax.set_xlim(-0.3, 5.2)
ax.grid(axis="x", visible=False)
fig.tight_layout(); save(fig, "fig4_resolution")
pd.DataFrame(rec, columns=["stratum", "prior", "median"]).to_csv(OUT + "fig4_data.csv", index=False)
print(pd.read_csv(OUT + "fig2_data.csv").round(2))
