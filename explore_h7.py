"""EXPLORATORY (not confirmatory): why does frequent replanning cost more energy here, when Dean (2013) found
more frequent revision is better?  Runs only on crops already used in the main run.
Measures:
  1. periodic replanning interval sweep (1, 2, 5, 10, 25 steps) vs event-triggered (steep-only)
  2. prior energy bias on edges: mean(prior energy - true energy) per prior type
  3. a candidate fix: online-calibrated prior (prior energies rescaled so that, on edges already sensed,
     their total matches the true total)
  python explore_h7.py --crops N --pairs P --workers W"""
import argparse, csv, json, math, random, time
from multiprocessing import Pool

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from sim import DIRS, Graph, Robot, disk, extract, prior_dem, shifted, run
from run_q1 import CELL, pairs
from h6 import prior_z

INTERVALS = [1, 2, 5, 10, 25]
PRIORS = [("M0", 40), ("M1", 40), ("M0", 8), ("none", None)]


def plan_cal(gt, gp, known, goal):
    """Like sim.plan, but unknown edges use prior energy * kappa, kappa = sum(true)/sum(prior) on known edges."""
    H, W = gt.H, gt.W; N = H * W; idx = np.arange(N).reshape(H, W)
    num = den = 0.0
    boths = []
    for k, (dy, dx) in enumerate(DIRS):
        both = known & shifted(known, dy, dx); boths.append(both)
        m = both & gt.ok[k] & gp.ok[k]
        num += gt.energy[k][m].sum(); den += gp.energy[k][m].sum()
    kappa = num / den if den > 0 else 1.0
    rows, cols, vals = [], [], []
    for k, (dy, dx) in enumerate(DIRS):
        both = boths[k]
        ok = np.where(both, gt.ok[k], gp.ok[k])
        en = np.where(both, gt.energy[k], kappa * gp.energy[k])
        ys, xs = np.nonzero(ok)
        rows.append(idx[ys, xs]); cols.append(idx[ys + dy, xs + dx]); vals.append(en[ys, xs] + 1e-6)
    A = csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N))
    _, pred = dijkstra(A.T.tocsr(), directed=True, indices=goal[0] * W + goal[1], return_predecessors=True)
    return pred, kappa


def run_cal(gt, gp, start, goal, sense_m, every, max_replans=2000):
    """Same driving loop as sim.run (periodic + steepness trigger), with the calibrated planner."""
    H, W = gt.H, gt.W; lut = {d: k for k, d in enumerate(DIRS)}
    known = np.zeros((H, W), bool); dy_d, dx_d = disk(sense_m / CELL)

    def sense(p):
        ys, xs = p[0] + dy_d, p[1] + dx_d
        m = (ys >= 0) & (ys < H) & (xs >= 0) & (xs < W); known[ys[m], xs[m]] = True
    sense(start); pos = start; dist = energy = 0.0; replans = 0; kappas = []
    pred, kap = plan_cal(gt, gp, known, goal); kappas.append(kap); path = extract(pred, pos, goal, W)
    while path is not None and pos != goal:
        i = 1; blocked = False
        while i < len(path):
            nxt = path[i]; k = lut[(nxt[0] - pos[0], nxt[1] - pos[1])]
            dist += gt.d[k]; energy += gt.energy[k][pos]; pos = nxt; i += 1; sense(pos)
            for a, b in zip(path[i - 1:], path[i:]):
                kk = lut[(b[0] - a[0], b[1] - a[1])]
                if known[a] and known[b] and not gt.ok[kk][a]:
                    blocked = True; break
            if blocked or (every and (i - 1) % every == 0):
                blocked = True; break
        if pos == goal:
            break
        replans += 1
        if replans > max_replans:
            break
        pred, kap = plan_cal(gt, gp, known, goal); kappas.append(kap); path = extract(pred, pos, goal, W)
    return dict(success=pos == goal, dist_m=dist, energy_kJ=energy / 1000, replans=replans,
                kappa_med=float(np.median(kappas)))


def edge_bias(gt, gp):
    """Mean (prior - true) energy and mean |prior - true| over edges feasible in both, kJ per edge."""
    d = [gp.energy[k][gt.ok[k] & gp.ok[k]] - gt.energy[k][gt.ok[k] & gp.ok[k]] for k in range(len(DIRS))]
    d = np.concatenate(d) / 1000
    t = np.concatenate([gt.energy[k][gt.ok[k]] for k in range(len(DIRS))]) / 1000
    return float(d.mean()), float(np.abs(d).mean()), float(t.mean())


def job(prod_np):
    prod, npairs = prod_np; t0 = time.time()
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float); rb = Robot(); gt = Graph(z, CELL, rb)
    P, _ = pairs(z, gt, npairs, random.Random(prod))
    rows, bias = [], {}
    for m, c in PRIORS:
        gp = Graph(prior_dem(z, CELL, None) if m == "none" else prior_z(z, prod, m, c), CELL, rb)
        bias[f"{m}_{c}"] = edge_bias(gt, gp)
        for pi, (s, g) in enumerate(P):
            o = run(gt, gt, s, g, CELL, None)
            modes = [("steep_only", None)] + [(f"every{k}", k) for k in INTERVALS]
            for name, k in modes:
                x = run(gt, gp, s, g, CELL, 20, replan_every=k)
                rows.append(dict(product=prod, pair=pi, prior=f"{m}_{c}", mode=name, cal=False, **x,
                                 oracle_energy_kJ=o["energy_kJ"], oracle_dist_m=o["dist_m"]))
            for name, k in (("steep_only", None), ("every5", 5)):
                x = run_cal(gt, gp, s, g, 20, k)
                rows.append(dict(product=prod, pair=pi, prior=f"{m}_{c}", mode=name, cal=True, **x,
                                 oracle_energy_kJ=o["energy_kJ"], oracle_dist_m=o["dist_m"]))
    return prod, rows, bias, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--crops", type=int, default=12); ap.add_argument("--pairs", type=int, default=3)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    meta = [r for r in csv.DictReader(open("results/main_pairs_meta.csv")) if r["excluded"] == "False"]
    prods = [r["product"] for r in meta if r["stratum"] == "rugged"][:a.crops // 2] + \
            [r["product"] for r in meta if r["stratum"] == "moderate"][:a.crops // 2]
    out, biases = [], {}
    with Pool(a.workers) as pool:
        for prod, rows, bias, dt in pool.imap_unordered(job, [(p, a.pairs) for p in prods]):
            out += rows; biases[prod] = bias; print(prod, f"{dt:.0f}s", flush=True)
    keys = list(out[0].keys()) + ["kappa_med"]
    with open("results/explore_h7_runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(keys))); w.writeheader(); w.writerows(out)
    json.dump(biases, open("results/explore_h7_bias.json", "w"), indent=1)


if __name__ == "__main__":
    main()


# ---- candidate fix 2: one consistent elevation map (sensed truth + bias-corrected prior), added after
# ---- the first exploratory look suggested an elevation inconsistency at the edge of the sensed region.
from scipy.ndimage import gaussian_filter

FUSE_SIGMA_M = 40.0


def fused_z(z_true, z_prior, known):
    """Sensed cells: true z. Unsensed: prior z + a smooth correction field (normalized Gaussian average of
    (true - prior) over sensed cells), falling back to the global mean offset far from sensed cells."""
    e = np.where(known, z_true - z_prior, 0.0); w = known.astype(float)
    s = FUSE_SIGMA_M / CELL
    num = gaussian_filter(e, s, mode="nearest"); den = gaussian_filter(w, s, mode="nearest")
    glob = e[known].mean() if known.any() else 0.0
    corr = np.where(den > 1e-3, num / np.maximum(den, 1e-12), glob)
    return np.where(known, z_true, z_prior + corr)


def plan_fused(gt, gp, z_true, z_prior, known, goal, rb):
    """Feasibility as in sim.plan (true where both ends sensed, prior otherwise); ENERGY from one fused DEM,
    so losing altitude inside the sensed area must be paid back on the way to the goal."""
    H, W = gt.H, gt.W; N = H * W; idx = np.arange(N).reshape(H, W)
    gf = Graph(fused_z(z_true, z_prior, known), CELL, rb)
    rows, cols, vals = [], [], []
    for k, (dy, dx) in enumerate(DIRS):
        both = known & shifted(known, dy, dx)
        ok = np.where(both, gt.ok[k], gp.ok[k]) & ~np.isnan(gf.dz[k])
        ys, xs = np.nonzero(ok)
        rows.append(idx[ys, xs]); cols.append(idx[ys + dy, xs + dx]); vals.append(gf.energy[k][ys, xs] + 1e-6)
    A = csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N))
    _, pred = dijkstra(A.T.tocsr(), directed=True, indices=goal[0] * W + goal[1], return_predecessors=True)
    return pred


def run_fused(gt, gp, z_true, z_prior, start, goal, sense_m, every, rb, max_replans=2000):
    H, W = gt.H, gt.W; lut = {d: k for k, d in enumerate(DIRS)}
    known = np.zeros((H, W), bool); dy_d, dx_d = disk(sense_m / CELL)

    def sense(p):
        ys, xs = p[0] + dy_d, p[1] + dx_d
        m = (ys >= 0) & (ys < H) & (xs >= 0) & (xs < W); known[ys[m], xs[m]] = True
    sense(start); pos = start; dist = energy = 0.0; replans = 0
    path = extract(plan_fused(gt, gp, z_true, z_prior, known, goal, rb), pos, goal, W)
    while path is not None and pos != goal:
        i = 1; blocked = False
        while i < len(path):
            nxt = path[i]; k = lut[(nxt[0] - pos[0], nxt[1] - pos[1])]
            dist += gt.d[k]; energy += gt.energy[k][pos]; pos = nxt; i += 1; sense(pos)
            for a, b in zip(path[i - 1:], path[i:]):
                kk = lut[(b[0] - a[0], b[1] - a[1])]
                if known[a] and known[b] and not gt.ok[kk][a]:
                    blocked = True; break
            if blocked or (every and (i - 1) % every == 0):
                blocked = True; break
        if pos == goal:
            break
        replans += 1
        if replans > max_replans:
            break
        path = extract(plan_fused(gt, gp, z_true, z_prior, known, goal, rb), pos, goal, W)
    return dict(success=pos == goal, dist_m=dist, energy_kJ=energy / 1000, replans=replans)


def job_fused(prod_np):
    prod, npairs = prod_np; t0 = time.time()
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float); rb = Robot(); gt = Graph(z, CELL, rb)
    P, _ = pairs(z, gt, npairs, random.Random(prod)); rows = []
    for m, c in PRIORS:
        zp = prior_dem(z, CELL, None) if m == "none" else prior_z(z, prod, m, c); gp = Graph(zp, CELL, rb)
        for pi, (s, g) in enumerate(P):
            o = run(gt, gt, s, g, CELL, None)
            for name, k in (("steep_only", None), ("every1", 1), ("every5", 5), ("every25", 25)):
                x = run_fused(gt, gp, z, zp, s, g, 20, k, rb)
                rows.append(dict(product=prod, pair=pi, prior=f"{m}_{c}", mode=name, fused=True, **x,
                                 oracle_energy_kJ=o["energy_kJ"], oracle_dist_m=o["dist_m"]))
    return prod, rows, time.time() - t0
