"""Export the live pusher-head frames (hexa_cip_tune.load_frames: every live_fsm episode from s5 on with overhead truth)
as one npz on the share, so the encoder fine-tuning (hexa_percept --cip-live, 2026-12-22) can run on the worker PC.

Fields: fov, per, head, pos [N,6,2] (robot frame, overhead truth), cip / cip_m [N,4], safety, stamp [N] (episode stamp,
int), task, frame. The training selects by stamp (--cip-live-before); nothing is held out here.

    python scripts/hexa_cip_ft_data.py --out cip_live_v1.npz
"""
import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from hexa_cip_tune import load_frames  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="cip_live_v1.npz")
    a = ap.parse_args()
    D = load_frames()
    stamp = np.array([int(u.split(":")[1]) for u in D["run"]], np.int64)
    out = {"fov": D["fov"], "per": D["per"], "head": D["head"].astype(np.float32), "pos": D["pos"].astype(np.float32),
           "cip": D["cip"], "cip_m": D["cip_m"], "safety": D["safety"], "stamp": stamp, "task": D["task"],
           "frame": D["frame"]}
    p = Path(a.out) if Path(a.out).is_absolute() else hp.share_dir() / a.out
    np.savez(p, **out)
    y = D["cip"][:, 3] & D["cip_m"][:, 3]
    print("saved", p, "frames", len(stamp), "episodes", len(np.unique(stamp)), "yellow in pusher", int(y.sum()),
          "max stamp", int(stamp.max()))


if __name__ == "__main__":
    main()
