"""Bring both fovea layouts together without rendering again (2026-12-27): the first run of hexa_gen_even (commit 3e4e10b)
kept only the evenly spread fovea, under the name fovea_rgb. Its drives repeat the originals on the share, so per episode the
warped fovea and the periphery come from the original and the new picture becomes fovea_u48. Same file layout as the
later version of hexa_gen_even writes; the original fovea is the one that v18c learned from.

Every episode is checked: same actions, poses, cans and head angles, and the converted warped fovea must look like the new one
(mean difference below 12 grey levels). One mismatch stops the job. Files already merged are skipped (resume).

    python -m netresearch.jobs submit --module hexa_even_merge --workers 14 even_merge"""
import argparse
import json
import os
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from . import hexa_percept as hp, hexa_res as R
from .hexa_gen_even import SETS, root

SAME = ("gt_robot_xy_yaw", "gt_cans_xy", "gt_head_pan_tilt_deg", "head_pan_deg", "head_tilt_deg")


def one(job):
    f, old = Path(job[0]), Path(job[1])
    with np.load(f) as z:
        if "fovea_u48" in z.files:
            return None
        new = {k: z[k] for k in z.files}
    with np.load(old / f.name) as z:
        ep = {k: z[k] for k in z.files}
    ok = np.array_equal(new["action_id"], ep["action_id"]) and all(np.allclose(new[k], ep[k], atol=1e-4, equal_nan=True) for k in SAME)
    u = new["fovea_rgb"]
    d = float(np.abs(R.to_even(ep["fovea_rgb"][::8], "const").astype(int) - u[::8]).mean()) if ok else np.nan
    if not ok or d > 12:
        raise RuntimeError(f"{f}: does not repeat the original (same drive {ok}, grey difference {d:.1f})")
    ep["fovea_u48"] = u
    tmp = f.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **ep)
    os.replace(tmp, f)
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["run"])
    ap.add_argument("--set", nargs="+", default=list(SETS), choices=list(SETS))
    ap.add_argument("--workers", type=int, default=14)
    ap.add_argument("--root", default="")
    ap.add_argument("--want", type=int, default=0, help="test: episodes expected instead of the full number")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    for name in a.set:
        t0 = time.time()
        F = [f for f in sorted(((Path(a.root) if a.root else root()) / name).glob("*.npz")) if not f.name.endswith(".tmp.npz")]
        want = a.want or SETS[name]["episodes"]
        if len(F) != want:
            raise SystemExit(f"{name}: {len(F)} episodes found, {want} wanted")
        with Pool(a.workers) as p:
            d = p.map(one, [(str(f), str(hp.share_dir() / SETS[name]["old"])) for f in F], chunksize=20)
        g = [x for x in d if x is not None]
        row = {"task": "even_merge", "set": name, "episodes": len(F), "merged": len(g), "grey_mean_max": [round(float(np.mean(g)), 2), round(float(np.max(g)), 2)] if g else None,
               "minutes": round((time.time() - t0) / 60, 1)}
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
