"""Yellow-only calibration of a pusher head (2026-12-23): shift the yellow logit of the checkpoint's cip head by --shift
(bias of output 3), red / green / blue stay bit-identical. v17sfy with the live rule (pixel gate 0.1, head votes p >= 0.5)
fired 5-7 steps early on yellow; shift -2.944 = logit(0.95) makes head votes need a raw p >= 0.95 and the gate a raw
p >= 0.68 (diagnosis on the temporal holdout: gate 0.5 / head 0.95 clean on yellow, but costly for red / blue).

    python scripts/hexa_cip_calib.py --base v17sfy --seed 0 --shift -2.944 --tag v17sfyc
"""
import argparse
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netresearch import hexa_percept as hp  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--shift", type=float, required=True)
    ap.add_argument("--col", type=int, default=3)
    ap.add_argument("--tag", required=True)
    a = ap.parse_args()
    ck = torch.load(hp.enc_path(a.base, a.seed), map_location="cpu")
    sd = {k: v.clone() for k, v in ck["cip_head"].items()}
    sd["bias"][a.col] += a.shift
    ck2 = dict(ck)
    ck2["cip_head"] = sd
    ck2["cip_calib"] = {"base": a.base, "seed": a.seed, "col": a.col, "shift": a.shift, "script": "hexa_cip_calib"}
    p = hp.enc_path(a.tag, 0)
    torch.save(ck2, p)
    print("saved", p, "bias", [round(float(x), 3) for x in sd["bias"]])


if __name__ == "__main__":
    main()
