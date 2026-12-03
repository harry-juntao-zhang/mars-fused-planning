"""Q1 simulator: energy-aware, slope-limited rover on a real HiRISE terrain crop,
with a prior DEM of a given resolution and an onboard sensor of a given range.

Grid: square cells of CELL metres (truth = 1 m HiRISE DTM block-averaged to CELL).
Physics (Mars): moving from cell i to neighbour j, horizontal distance d, height change dz:
    E = max(0, m g (Crr d + dz)) / eta        (no regenerative braking)
    forbidden if |dz| / d > tan(theta_max)
Robot belief: an edge uses the TRUE dz once both of its cells have been sensed, else the PRIOR dz.
Planning: exact minimum-energy path on the belief graph (Dijkstra from the goal, scipy, C speed).
Replanning: whenever the remaining planned path crosses an edge the robot now KNOWS is too steep.
"""
import math
from dataclasses import dataclass

import numpy as np
from scipy.ndimage import zoom
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]


@dataclass
class Robot:
    mass: float = 1025.0      # kg (Perseverance class)
    g: float = 3.71           # m/s^2, Mars
    crr: float = 0.10         # rolling resistance on Mars regolith (assumption, varied in sensitivity)
    eta: float = 0.6          # drivetrain efficiency (scales energy only; cannot change optimal routes)
    max_slope_deg: float = 20.0


def prior_dem(z_true, cell, prior_cell):
    """Coarse prior: block mean at prior_cell, then smooth bilinear upsampling back to the grid.
    prior_cell=None -> no elevation prior (flat world)."""
    if prior_cell is None:
        return np.zeros_like(z_true)
    k = max(1, int(round(prior_cell / cell)))
    if k == 1:
        return z_true.copy()
    H, W = z_true.shape
    Hc, Wc = H // k, W // k
    zc = z_true[:Hc * k, :Wc * k].reshape(Hc, k, Wc, k).mean(axis=(1, 3))
    zu = zoom(zc, (H / Hc, W / Wc), order=1)
    return zu[:H, :W]


class Graph:
    """Static per-direction edge arrays for one DEM (truth or prior)."""

    def __init__(self, z, cell, robot: Robot):
        self.H, self.W = z.shape
        mg = robot.mass * robot.g
        tanmax = math.tan(math.radians(robot.max_slope_deg))
        self.dz, self.ok, self.energy, self.d = [], [], [], []
        for dy, dx in DIRS:
            d = cell * math.hypot(dy, dx)
            zn = np.full_like(z, np.nan)
            zn[max(0, -dy):self.H - max(0, dy), max(0, -dx):self.W - max(0, dx)] = \
                z[max(0, dy):self.H - max(0, -dy), max(0, dx):self.W - max(0, -dx)]
            dz = zn - z
            self.dz.append(dz)
            self.d.append(d)
            self.ok.append((np.abs(dz) / d <= tanmax) & ~np.isnan(dz))
            self.energy.append(np.maximum(0.0, mg * (robot.crr * d + dz)) / robot.eta)


def shifted(mask, dy, dx):
    H, W = mask.shape
    out = np.zeros_like(mask)
    out[max(0, -dy):H - max(0, dy), max(0, -dx):W - max(0, dx)] = \
        mask[max(0, dy):H - max(0, -dy), max(0, dx):W - max(0, -dx)]
    return out


def plan(gt: Graph, gp: Graph, known, goal):
    """Min-energy successor map toward goal on the belief graph. Returns next-hop array (flat idx) and cost-to-go."""
    H, W = gt.H, gt.W
    N = H * W
    idx = np.arange(N).reshape(H, W)
    rows, cols, vals = [], [], []
    for k, (dy, dx) in enumerate(DIRS):
        both = known & shifted(known, dy, dx) if known is not None else None
        ok = np.where(both, gt.ok[k], gp.ok[k]) if both is not None else gp.ok[k]
        en = np.where(both, gt.energy[k], gp.energy[k]) if both is not None else gp.energy[k]
        ys, xs = np.nonzero(ok)
        rows.append(idx[ys, xs]); cols.append(idx[ys + dy, xs + dx]); vals.append(en[ys, xs] + 1e-6)
    A = csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N))
    dist, pred = dijkstra(A.T.tocsr(), directed=True, indices=goal[0] * W + goal[1], return_predecessors=True)
    return pred, dist  # on the transposed graph, pred[v] = next hop from v toward goal


def extract(pred, start, goal, W):
    path = [start]
    v = start[0] * W + start[1]
    g = goal[0] * W + goal[1]
    while v != g:
        v = pred[v]
        if v < 0:
            return None
        path.append(divmod(int(v), W))
    return path


def disk(r_cells):
    r = int(math.ceil(r_cells))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    m = yy ** 2 + xx ** 2 <= r_cells ** 2
    return yy[m], xx[m]


def run(gt: Graph, gp: Graph, start, goal, cell, sense_m, max_replans=2000, replan_every=None, record=False):
    """Drive from start to goal. sense_m=None -> plan once on the prior and never sense (only valid if prior = truth).
    Returns metrics measured on the TRUE terrain."""
    H, W = gt.H, gt.W
    lut = {d: k for k, d in enumerate(DIRS)}
    known = np.zeros((H, W), bool) if sense_m else None
    if sense_m:
        dy_d, dx_d = disk(sense_m / cell)

        def sense(p):
            ys, xs = p[0] + dy_d, p[1] + dx_d
            m = (ys >= 0) & (ys < H) & (xs >= 0) & (xs < W)
            known[ys[m], xs[m]] = True
        sense(start)
    pos = start
    dist = energy = 0.0
    replans = 0
    trail = [start]
    pred, _ = plan(gt, gp, known, goal)
    path = extract(pred, pos, goal, W)
    while path is not None and pos != goal:
        i = 1
        blocked = False
        while i < len(path):
            nxt = path[i]
            k = lut[(nxt[0] - pos[0], nxt[1] - pos[1])]
            if not gt.ok[k][pos]:  # can only happen when not sensing; treat as blocked
                blocked = True; break
            dist += gt.d[k]; energy += gt.energy[k][pos]
            pos = nxt; i += 1
            if record:
                trail.append(pos)
            if sense_m:
                sense(pos)
                for a, b in zip(path[i - 1:], path[i:]):
                    kk = lut[(b[0] - a[0], b[1] - a[1])]
                    if known[a] and known[b] and not gt.ok[kk][a]:
                        blocked = True; break
                if blocked:
                    break
                if replan_every and (i - 1) % replan_every == 0:   # exploratory: periodic replanning on new info
                    blocked = True
                    break
        if pos == goal:
            break
        if not sense_m:
            break
        replans += 1
        if replans > max_replans:
            break
        pred, _ = plan(gt, gp, known, goal)
        path = extract(pred, pos, goal, W)
    out = dict(success=pos == goal, dist_m=dist, energy_kJ=energy / 1000, replans=replans)
    if record:
        out["trail"] = trail
    return out
