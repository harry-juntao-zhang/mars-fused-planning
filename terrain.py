"""Sample terrain crops from random HiRISE DTMs (seeded, reproducible).
For each sampled DTM product: pick a random 1200 m x 1200 m window with no missing data,
read it averaged to CELL-metre cells. Saves data/crops/<product>.npz (z, meta)."""
import argparse
import csv
import os
import random

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.windows import Window

CELL = 4.0
SIZE_M = 1200


def candidates(catalog):
    rows = list(csv.DictReader(open(catalog)))
    # one 1 m equirectangular DTM per stereo pair (DTEEC*), sorted for reproducibility
    best = {}
    for r in rows:
        f = r["url"].rsplit("/", 1)[1]
        if f.startswith("DTEEC"):
            best.setdefault(r["product"], r["url"])
    return sorted(best.items())


def crop(url, rng, tries=12):
    with rasterio.open("/vsicurl/" + url) as src:
        res = src.res[0]
        n = int(round(SIZE_M / res))
        out = int(SIZE_M / CELL)
        if src.width < n or src.height < n:
            return None, "too small"
        for _ in range(tries):
            c0 = rng.randrange(0, src.width - n + 1)
            r0 = rng.randrange(0, src.height - n + 1)
            # cheap check on a coarse read first
            chk = src.read(1, window=Window(c0, r0, n, n), out_shape=(30, 30), resampling=Resampling.nearest)
            if (chk < -1e30).any():
                continue
            z = src.read(1, window=Window(c0, r0, n, n), out_shape=(out, out), resampling=Resampling.average,
                         masked=True)
            if np.ma.count_masked(z) == 0 and (z.data > -1e30).all():
                return dict(z=z.data.astype(np.float32), res_src=res, col=c0, row=r0, n_src=n), "ok"
        return None, "no valid window"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--catalog", default="data/hirise_dtm_catalog.csv")
    ap.add_argument("--out", default="data/crops")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cands = candidates(a.catalog)
    rng = random.Random(a.seed)
    order = rng.sample(range(len(cands)), len(cands))
    from concurrent.futures import ThreadPoolExecutor

    def work(i):
        prod, url = cands[i]
        path = os.path.join(a.out, prod + ".npz")
        if os.path.exists(path):
            return prod, "cached"
        try:
            res, why = crop(url, random.Random(f"{a.seed}-{prod}"))
        except Exception as e:  # network or format error: record and move on
            res, why = None, f"error {type(e).__name__}"
        if res:
            np.savez_compressed(path, **res, product=prod, url=url)
        return prod, why

    got, log, pos = 0, [], 0
    with ThreadPoolExecutor(a.workers) as ex:
        while got < a.n and pos < len(order):
            batch = order[pos:pos + a.workers * 2]; pos += len(batch)
            for prod, why in ex.map(work, batch):       # results kept in the seeded order
                log.append((pos, prod, why)); print(prod, why, flush=True)
                if why in ("ok", "cached"):
                    got += 1
    with open(os.path.join(a.out, "sampling_log.csv"), "a", newline="") as f:
        csv.writer(f).writerows(log)
    print(f"{got} crops; {len(cands)} candidate DTMs")


if __name__ == "__main__":
    main()
