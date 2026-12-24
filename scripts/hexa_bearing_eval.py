"""Bearing of the cans as the live code reads it (ProveNet 2026-12-14: yellow at the goal-A end held in sector 3 while
the true bearing swept from -18 to +22 deg, robot overshoots).

Per encoder, on the frames of the chosen series with overhead truth: every can that is in view and trusted, split by
colour x distance (< 0.4, 0.4-0.7, >= 0.7 m from the robot centre) x place on the table (goal-A end x < -0.45, goal-B
end x > 0.45, middle). Reported: n, visibility recall (p > 0.5), on the detected ones the median absolute and median
signed bearing error (deg, + = encoder reads the can further left), the share with |error| > 15 deg, and the share
where the code sector (45 deg, robot/target_memory.sector8) matches the true one.

    python scripts/hexa_bearing_eval.py --encoders v17h --series ab01,ab02,ab03,k01,k02,k03,k04,ta01 [--out ...]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from hexa_block_eval import frames  # noqa: E402
from hexa_range_eval import load_enc  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

COL = ("R", "G", "B", "Y")
DBIN = (("<0.4", 0.0, 0.4), ("0.4-0.7", 0.4, 0.7), (">=0.7", 0.7, 9.0))


def place(x):
    return np.where(x < -0.45, "A", np.where(x > 0.45, "B", "mid"))


def sector8(deg):
    return np.floor((deg + 180.0) / 45.0).astype(int) % 8


def cell(det, err, sec_ok):
    n = int(len(det))
    if n == 0:
        return None
    e = err[det]
    return {"n": n, "rec": round(float(det.mean()), 3),
            "abs_med": round(float(np.median(np.abs(e))), 1) if len(e) else None,
            "signed_med": round(float(np.median(e)), 1) if len(e) else None,
            "gt15": round(float((np.abs(e) > 15).mean()), 3) if len(e) else None,
            "sector_ok": round(float(sec_ok[det].mean()), 3) if len(e) else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoders", nargs="+", required=True)
    ap.add_argument("--series", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    torch.set_num_threads(8)
    D = frames(a.series.split(","))
    print("frames", len(D["run"]), flush=True)
    gt = D["pos"][:, :4]
    r = np.linalg.norm(gt, axis=-1)
    bg = np.degrees(np.arctan2(gt[..., 1], gt[..., 0]))
    ok = D["vis"][:, :4] & D["m"][:, :4] & D["pm"][:, :4]
    pl = place(np.nan_to_num(D["cans_abs"][..., 0]))
    for tag in a.encoders:
        E, Rg = load_enc(tag)
        P, Vp, _ = hp.rng_predict(E, Rg, D["fov"], D["per"], D["head"])
        bp = np.degrees(np.arctan2(P[:, :4, 1], P[:, :4, 0]))
        err = (bp - bg + 180.0) % 360.0 - 180.0
        sec_ok = sector8(bp) == sector8(bg)
        det = Vp[:, :4] > 0.5
        row = {"encoder": tag, "series": a.series, "n": int(len(D["run"])), "cells": {}}
        for k, c in enumerate(COL):
            for dn, lo, hi in DBIN:
                for p in ("A", "mid", "B", "all"):
                    s = ok[:, k] & (r[:, k] >= lo) & (r[:, k] < hi) & ((pl[:, k] == p) if p != "all" else True)
                    v = cell(det[s, k], err[s, k], sec_ok[s, k])
                    if v:
                        row["cells"][f"{c}|{dn}|{p}"] = v
            s = ok[:, k]
            row["cells"][f"{c}|all|all"] = cell(det[s, k], err[s, k], sec_ok[s, k])
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
