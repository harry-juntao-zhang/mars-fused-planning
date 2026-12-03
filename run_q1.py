"""Main Q1 experiment, exactly as in PROTOCOL.md.
  python run_q1.py [--crr 0.1] [--max_slope 20] [--noise 0] [--tag main]
Writes results/<tag>_runs.csv (one row per pair x condition) and results/crops.csv."""
import argparse
import csv
import glob
import math
import os
import random
import time
from multiprocessing import Pool

import numpy as np

from sim import Graph, Robot, extract, plan, prior_dem, run

CELL = 4.0
PRIORS = [8, 20, 40, 100, 200, None]
RADII = [20, 40, 60]
STRATA = [("benign", 0, 8), ("moderate", 8, 15), ("rugged", 15, 99)]


def ruggedness(z):
    gy, gx = np.gradient(z, CELL)
    s = np.degrees(np.arctan(np.hypot(gx, gy)))
    return float(np.percentile(s, 90)), float(np.median(s)), float((s > 20).mean())


def sampling_order(crop_dir):
    order = []
    for row in csv.reader(open(os.path.join(crop_dir, "sampling_log.csv"))):
        prod, why = (row[1], row[2]) if len(row) >= 3 else (row[0], row[1])
        if why in ("ok", "cached") and prod not in order:
            order.append(prod)
    return order


def select_crops(crop_dir, per_stratum=20):
    rows = []
    for prod in sampling_order(crop_dir):
        f = os.path.join(crop_dir, prod + ".npz")
        if not os.path.exists(f):
            continue
        z = np.load(f)["z"].astype(float)
        p90, med, frac20 = ruggedness(z)
        st = next(n for n, lo, hi in STRATA if lo <= p90 < hi)
        rows.append(dict(product=prod, p90_slope=p90, median_slope=med, frac_over20=frac20,
                         relief_m=float(z.max() - z.min()), stratum=st))
    counts = {n: 0 for n, _, _ in STRATA}
    for r in rows:
        r["selected"] = counts[r["stratum"]] < per_stratum
        counts[r["stratum"]] += r["selected"]
    return rows


def pairs(z, gt, n, rng, max_tries=2000):
    gy, gx = np.gradient(z, CELL)
    sl = np.degrees(np.arctan(np.hypot(gx, gy)))
    ys, xs = np.nonzero(sl[3:-3, 3:-3] < 10); ys += 3; xs += 3
    out, tries = [], 0
    if len(ys) < 2:
        return out, tries
    while len(out) < n and tries < max_tries:
        tries += 1
        i, j = rng.randrange(len(ys)), rng.randrange(len(ys))
        if not 400 <= CELL * math.hypot(ys[i] - ys[j], xs[i] - xs[j]) <= 800:
            continue
        s, g = (int(ys[i]), int(xs[i])), (int(ys[j]), int(xs[j]))
        pred, _ = plan(gt, gt, None, g)
        if extract(pred, s, g, gt.W) is None:
            continue
        out.append((s, g))
    return out, tries


def crop_job(args):
    path, robot_kw, noise, n_pairs = args
    d = np.load(path); z = d["z"].astype(float); prod = str(d["product"])
    robot = Robot(**robot_kw)
    gt = Graph(z, CELL, robot)
    P, tries = pairs(z, gt, n_pairs, random.Random(prod))
    nrng = np.random.default_rng(abs(hash(prod)) % 2**32)
    graphs = {}
    for pc in PRIORS:
        zp = prior_dem(z, CELL, pc)
        if noise and pc is not None:
            zp = zp + nrng.normal(0, noise, size=zp.shape) if pc <= CELL else \
                prior_dem(z + 0, CELL, pc) + _smooth_noise(z.shape, pc, noise, nrng)
        graphs[pc] = Graph(zp, CELL, robot)
    rows = []
    for pi, (s, g) in enumerate(P):
        o = run(gt, gt, s, g, CELL, None)
        for pc in PRIORS:
            for R in RADII:
                t = time.time()
                r = run(gt, graphs[pc], s, g, CELL, R)
                rows.append(dict(product=prod, pair=pi, start=s, goal=g, prior=("none" if pc is None else pc), R=R,
                                 success=r["success"], dist_m=r["dist_m"], energy_kJ=r["energy_kJ"],
                                 replans=r["replans"], oracle_dist_m=o["dist_m"], oracle_energy_kJ=o["energy_kJ"],
                                 sec=round(time.time() - t, 3)))
    return rows, dict(product=prod, pair_tries=tries, n_pairs=len(P))


def _smooth_noise(shape, pc, sigma, rng):
    """Noise on the coarse grid, upsampled like the prior (an error that is smooth at the prior's scale)."""
    from scipy.ndimage import zoom
    k = max(1, int(round(pc / CELL)))
    H, W = shape
    e = rng.normal(0, sigma, size=(H // k, W // k))
    return zoom(e, (H / e.shape[0], W / e.shape[1]), order=1)[:H, :W]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--crops", default="data/crops")
    ap.add_argument("--tag", default="main")
    ap.add_argument("--crr", type=float, default=0.10)
    ap.add_argument("--max_slope", type=float, default=20.0)
    ap.add_argument("--noise", type=float, default=0.0, help="std (m) of prior DEM error")
    ap.add_argument("--pairs", type=int, default=10)
    ap.add_argument("--per_stratum", type=int, default=20)
    ap.add_argument("--workers", type=int, default=min(12, max(1, (os.cpu_count() or 2) - 2)))
    a = ap.parse_args()
    os.makedirs("results", exist_ok=True)
    crops = select_crops(a.crops, a.per_stratum)
    sel = [c for c in crops if c["selected"]]
    print({n: sum(c["stratum"] == n for c in sel) for n, _, _ in STRATA}, "selected crops;",
          {n: sum(c["stratum"] == n for c in crops) for n, _, _ in STRATA}, "available")
    robot_kw = dict(crr=a.crr, max_slope_deg=a.max_slope)
    t0 = time.time(); all_rows, meta = [], []
    queue = {n: [c for c in crops if c["stratum"] == n and not c["selected"]] for n, _, _ in STRATA}
    todo = list(sel)
    used = set()
    with Pool(a.workers) as pool:
        while todo:
            jobs = [(os.path.join(a.crops, c["product"] + ".npz"), robot_kw, a.noise, a.pairs) for c in todo]
            strat = {c["product"]: c["stratum"] for c in todo}
            todo = []
            for rows, m in pool.imap_unordered(crop_job, jobs):
                used.add(m["product"])
                m["stratum"] = strat[m["product"]]
                if m["n_pairs"] < 5:     # change log v1.1: too few valid start/goal pairs -> replace
                    m["excluded"] = True; meta.append(m)
                    if queue[m["stratum"]]:
                        todo.append(queue[m["stratum"]].pop(0))
                    print(f"  excluded {m['product']} ({m['n_pairs']} pairs), replaced", flush=True)
                    continue
                m["excluded"] = False
                all_rows += rows; meta.append(m)
                print(f"[{len(set(r['product'] for r in all_rows))}] {m['product']} {m['stratum']} pairs {m['n_pairs']} "
                      f"(tries {m['pair_tries']}) {time.time() - t0:.0f}s", flush=True)
    final = set(r["product"] for r in all_rows)
    for c in crops:
        c["selected"] = c["product"] in final
    for name in (f"results/crops_{a.tag}.csv",) + (("results/crops.csv",) if a.tag == "main" else ()):
        with open(name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(crops[0])); w.writeheader(); w.writerows(crops)
    with open(f"results/{a.tag}_runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0])); w.writeheader(); w.writerows(all_rows)
    with open(f"results/{a.tag}_pairs_meta.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(meta[0])); w.writeheader(); w.writerows(meta)
    print("done", len(all_rows), "runs")


if __name__ == "__main__":
    main()
