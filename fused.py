"""Fused belief (PROTOCOL v1.5): one consistent elevation map = sensed truth + bias-corrected prior.
run_belief(..., belief="mixed") is exactly sim.run; belief="fused" plans energy on the fused map."""
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from sim import DIRS, Graph, disk, extract, run, shifted

FUSE_SIGMA_M = 40.0


def fused_z(z_true, z_prior, known, cell, sigma_m=None):
    sigma_m = FUSE_SIGMA_M if sigma_m is None else sigma_m
    e = np.where(known, z_true - z_prior, 0.0); w = known.astype(float)
    if not np.isfinite(sigma_m):   # global offset only
        return np.where(known, z_true, z_prior + (e[known].mean() if known.any() else 0.0))
    s = sigma_m / cell
    num = gaussian_filter(e, s, mode="nearest"); den = gaussian_filter(w, s, mode="nearest")
    glob = e[known].mean() if known.any() else 0.0
    corr = np.where(den > 1e-3, num / np.maximum(den, 1e-12), glob)
    return np.where(known, z_true, z_prior + corr)


def plan_fused(gt, gp, z_true, z_prior, known, goal, cell, rb, sigma_m=None):
    H, W = gt.H, gt.W; N = H * W; idx = np.arange(N).reshape(H, W)
    gf = Graph(fused_z(z_true, z_prior, known, cell, sigma_m), cell, rb)
    rows, cols, vals = [], [], []
    for k, (dy, dx) in enumerate(DIRS):
        both = known & shifted(known, dy, dx)
        ok = np.where(both, gt.ok[k], gp.ok[k]) & ~np.isnan(gf.dz[k])
        ys, xs = np.nonzero(ok)
        rows.append(idx[ys, xs]); cols.append(idx[ys + dy, xs + dx]); vals.append(gf.energy[k][ys, xs] + 1e-6)
    A = csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N))
    _, pred = dijkstra(A.T.tocsr(), directed=True, indices=goal[0] * W + goal[1], return_predecessors=True)
    return pred


def run_belief(gt, gp, z_true, z_prior, start, goal, cell, sense_m, every, rb, belief, max_replans=2000, sigma_m=None):
    if belief == "mixed":
        return run(gt, gp, start, goal, cell, sense_m, max_replans=max_replans, replan_every=every)
    H, W = gt.H, gt.W; lut = {d: k for k, d in enumerate(DIRS)}
    known = np.zeros((H, W), bool); dy_d, dx_d = disk(sense_m / cell)

    def sense(p):
        ys, xs = p[0] + dy_d, p[1] + dx_d
        m = (ys >= 0) & (ys < H) & (xs >= 0) & (xs < W); known[ys[m], xs[m]] = True
    sense(start); pos = start; dist = energy = 0.0; replans = 0
    path = extract(plan_fused(gt, gp, z_true, z_prior, known, goal, cell, rb, sigma_m), pos, goal, W)
    while path is not None and pos != goal:
        i = 1; blocked = False
        while i < len(path):
            nxt = path[i]; k = lut[(nxt[0] - pos[0], nxt[1] - pos[1])]
            if not gt.ok[k][pos]:
                blocked = True; break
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
        path = extract(plan_fused(gt, gp, z_true, z_prior, known, goal, cell, rb, sigma_m), pos, goal, W)
    return dict(success=pos == goal, dist_m=dist, energy_kJ=energy / 1000, replans=replans)
