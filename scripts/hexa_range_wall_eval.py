"""Can distance near the walls (2026-12-15, ProveNet vq2: yellow 7 cm before the +y wall, live 'near' at 0.24 m).

Per encoder, cans in view and trusted with GT distance robot centre -> can r < 0.7 m, split by colour x place (wall:
|y| > 0.25 or |x| > 0.5 on the table, else open) x GT bin (<0.3, 0.3-0.45, 0.45-0.7): n, median signed error and median
|error| of the live distance read-out (range head dist_cls, m), and agreement of the live code_v0 dist bin
(r - FRONT: < 0.15 / < 0.30 / < 0.60 / else) with the GT bin, plus the share read one bin too near.

    python scripts/hexa_range_wall_eval.py --encoders v17h v17q --series vq01,vq02 [--out results/hexa_range_wall_eval.jsonl]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from hexa_block_eval import frames  # noqa: E402
from hexa_range_eval import load_enc  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

COL = ("R", "G", "B", "Y")
FRONT = 0.085
GB = (("<0.3", 0.0, 0.3), ("0.3-0.45", 0.3, 0.45), ("0.45-0.7", 0.45, 0.7))


def code_bin(r):
    d = r - FRONT
    return np.where(d < 0.15, 0, np.where(d < 0.30, 1, np.where(d < 0.60, 2, 3)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoders", nargs="+", required=True)
    ap.add_argument("--series", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    D = frames(a.series.split(","))
    print("frames", len(D["frame"]))
    gt = np.linalg.norm(D["pos"][:, :4], axis=-1)
    xy = np.nan_to_num(D["cans_abs"])
    wall = (np.abs(xy[..., 1]) > 0.25) | (np.abs(xy[..., 0]) > 0.5)
    ok = D["vis"][:, :4] & D["m"][:, :4] & D["pm"][:, :4] & (gt < 0.7)
    for tag in a.encoders:
        _, V, R = hp.rng_predict(*load_enc(tag), D["fov"], D["per"], D["head"])
        rd = R["dist_cls"][:, :4]
        cells = {}
        for k, c in enumerate(COL):
            for pl, pm in (("wall", wall[:, k]), ("open", ~wall[:, k]), ("all", np.ones(len(gt), bool))):
                for name, lo, hi in GB + (("all", 0.0, 0.7),):
                    w = ok[:, k] & pm & (gt[:, k] >= lo) & (gt[:, k] < hi) & (V[:, k] > 0.5)
                    if w.sum() < 3:
                        continue
                    e = rd[w, k] - gt[w, k]
                    bp, bg = code_bin(rd[w, k]), code_bin(gt[w, k])
                    cells[f"{c}|{pl}|{name}"] = {"n": int(w.sum()), "signed_med": round(float(np.median(e)), 3),
                                                 "abs_med": round(float(np.median(np.abs(e))), 3),
                                                 "bin_ok": round(float((bp == bg).mean()), 3),
                                                 "bin_near": round(float((bp < bg).mean()), 3)}
        res = {"encoder": tag, "series": a.series, "cells": cells}
        print(json.dumps(res))
        if a.out:
            with open(a.out, "a") as f:
                f.write(json.dumps(res) + "\n")


if __name__ == "__main__":
    main()
