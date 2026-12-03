"""Realistic onboard sensing for PROTOCOL v1.8 (J2).
- Occlusion: a cell inside radius R is observed only if the line of sight from the camera (rover cell, true
  height + EYE_M) to the cell's surface is not blocked by true terrain in between.
- Range-dependent height noise: an observation at range r has sigma(r) = sigma0 * (r / 10 m)^2 (stereo error
  grows with range squared); each cell keeps its lowest-sigma observation (z_meas = true + N(0, sigma)).
- The planner sees z_meas on observed cells (never the truth). Driving energy is always charged on the truth.
- If the rover tries an edge that is truly too steep (possible when noise hides a slope), the edge is marked
  failed and the rover replans (a real rover's hazard sensors would stop it)."""
import math

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from sim import DIRS, Graph, extract, shifted
from fused import fused_z

EYE_M = 2.0


def _disk_rays(r_cells, cell):
    """Offsets of cells within radius, and for each, sample points along the ray (fractional offsets)."""
    R = int(math.ceil(r_cells)); offs, rays, dists = [], [], []
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            d = math.hypot(dy, dx)
            if d > r_cells or d == 0:
                continue
            n = max(1, int(math.ceil(d * 2)))
            ts = np.arange(1, n) / n
            offs.append((dy, dx)); rays.append(np.stack([ts * dy, ts * dx], 1)); dists.append(d * cell)
    return offs, rays, np.array(dists)


class Sensor:
    def __init__(self, z_true, cell, R, occl, sigma0, rng):
        self.z, self.cell, self.occl, self.sigma0, self.rng = z_true, cell, occl, sigma0, rng
        self.H, self.W = z_true.shape
        self.offs, self.rays, self.dist = _disk_rays(R / cell, cell)
        self.known = np.zeros(z_true.shape, bool)
        self.sig = np.full(z_true.shape, np.inf)
        self.zm = np.full(z_true.shape, np.nan)

    def _bilinear(self, ys, xs):
        y0 = np.clip(np.floor(ys).astype(int), 0, self.H - 2); x0 = np.clip(np.floor(xs).astype(int), 0, self.W - 2)
        fy, fx = ys - y0, xs - x0; z = self.z
        return (z[y0, x0] * (1 - fy) * (1 - fx) + z[y0 + 1, x0] * fy * (1 - fx) +
                z[y0, x0 + 1] * (1 - fy) * fx + z[y0 + 1, x0 + 1] * fy * fx)

    def sense(self, p):
        y, x = p; eye = self.z[y, x] + EYE_M
        # own cell is always known exactly enough (wheel contact): sigma ~ 0
        cand = [((y, x), 0.0)]
        for (dy, dx), ray, d in zip(self.offs, self.rays, self.dist):
            ty, tx = y + dy, x + dx
            if not (0 <= ty < self.H and 0 <= tx < self.W):
                continue
            if self.occl and len(ray):
                ys, xs = y + ray[:, 0], x + ray[:, 1]
                ok = (ys >= 0) & (ys <= self.H - 1) & (xs >= 0) & (xs <= self.W - 1)
                ys, xs = ys[ok], xs[ok]
                if len(ys):
                    t = np.hypot(ys - y, xs - x) / math.hypot(dy, dx)
                    sight = eye + (self.z[ty, tx] - eye) * t          # height of the sight line along the ray
                    if (self._bilinear(ys, xs) > sight + 1e-6).any():
                        continue
            cand.append(((ty, tx), self.sigma0 * (d / 10.0) ** 2))
        for (cy, cx), s in cand:
            if s < self.sig[cy, cx]:
                self.sig[cy, cx] = s
                self.zm[cy, cx] = self.z[cy, cx] + (self.rng.normal(0, s) if s > 0 else 0.0)
                self.known[cy, cx] = True


def _plan(gt_ok_failed, gp, z_prior, sensor, goal, cell, rb, belief):
    H, W = sensor.H, sensor.W; N = H * W; idx = np.arange(N).reshape(H, W); known = sensor.known
    zk = np.where(known, sensor.zm, z_prior)
    gm = Graph(zk, cell, rb)                                       # measured heights where known
    ge = Graph(fused_z(zk, z_prior, known, cell), cell, rb) if belief == "fused" else None
    rows, cols, vals = [], [], []
    for k, (dy, dx) in enumerate(DIRS):
        both = known & shifted(known, dy, dx)
        ok = np.where(both, gm.ok[k], gp.ok[k]) & ~np.isnan(gm.dz[k]) & ~gt_ok_failed[k]
        en = ge.energy[k] if belief == "fused" else np.where(both, gm.energy[k], gp.energy[k])
        ys, xs = np.nonzero(ok)
        rows.append(idx[ys, xs]); cols.append(idx[ys + dy, xs + dx]); vals.append(en[ys, xs] + 1e-6)
    A = csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N))
    _, pred = dijkstra(A.T.tocsr(), directed=True, indices=goal[0] * W + goal[1], return_predecessors=True)
    return pred, gm


def run_sensed(gt, gp, z_true, z_prior, start, goal, cell, R, every, rb, belief, occl, sigma0, rng, max_replans=2000):
    H, W = gt.H, gt.W; lut = {d: k for k, d in enumerate(DIRS)}
    sen = Sensor(z_true, cell, R, occl, sigma0, rng)
    failed = [np.zeros((H, W), bool) for _ in DIRS]
    sen.sense(start); pos = start; dist = energy = 0.0; replans = 0; failures = 0
    pred, gm = _plan(failed, gp, z_prior, sen, goal, cell, rb, belief); path = extract(pred, pos, goal, W)
    while path is not None and pos != goal:
        i = 1; blocked = False
        while i < len(path):
            nxt = path[i]; k = lut[(nxt[0] - pos[0], nxt[1] - pos[1])]
            if not gt.ok[k][pos]:                                  # truly too steep: hazard stop
                failed[k][pos] = True; failures += 1; blocked = True; break
            dist += gt.d[k]; energy += gt.energy[k][pos]; pos = nxt; i += 1; sen.sense(pos)
            known = sen.known
            zk = np.where(known, sen.zm, z_prior); gmk = None
            for a, b in zip(path[i - 1:], path[i:]):              # steepness trigger on MEASURED heights
                if known[a] and known[b]:
                    kk = lut[(b[0] - a[0], b[1] - a[1])]
                    d = gt.d[kk]
                    if abs(zk[b] - zk[a]) / d > math.tan(math.radians(rb.max_slope_deg)):
                        blocked = True; break
            if blocked or (every and (i - 1) % every == 0):
                blocked = True; break
        if pos == goal:
            break
        replans += 1
        if replans > max_replans:
            break
        pred, gm = _plan(failed, gp, z_prior, sen, goal, cell, rb, belief); path = extract(pred, pos, goal, W)
    return dict(success=pos == goal, dist_m=dist, energy_kJ=energy / 1000, replans=replans, hazard_stops=failures)
