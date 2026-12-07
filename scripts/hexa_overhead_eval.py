"""Score encoders on live frames with overhead-camera truth (scripts/hexa_overhead_export.py): per run and object,
visibility recall / false-alarm rate on labelled frames (threshold 0.5), and for frames where the object is in view
and seen: median signed distance error (read - true) and median position error, with the goals split by true distance.

    python scripts/hexa_overhead_eval.py v8live v9live_t --runs 47 50
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netresearch.hexa_percept import Encoder, enc_path, share_dir  # noqa: E402

NAMES = ["red", "green", "blue", "yellow", "A", "B"]


@torch.no_grad()
def read(tag, d):
    E = Encoder()
    E.load_state_dict(torch.load(enc_path(tag, 0), map_location="cpu")["state_dict"])
    E.eval()
    _, pos, vl = E(torch.from_numpy(d["fov"]), torch.from_numpy(d["per"]), torch.from_numpy(d["head"]))
    return pos.numpy(), torch.sigmoid(vl).numpy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("encoders", nargs="+")
    ap.add_argument("--data", default="real_overhead_v1.npz")
    ap.add_argument("--runs", nargs="*", default=None)
    a = ap.parse_args()
    d = dict(np.load(share_dir() / a.data))
    runs = a.runs or sorted(set(d["run"].tolist()))
    for tag in a.encoders:
        pos, vis = read(tag, d)
        print("==", tag)
        for run in runs + ["all"]:
            k = np.isin(d["run"], runs) if run == "all" else d["run"] == run
            parts = []
            for o in range(6):
                m, v, s = d["m"][k, o], d["vis"][k, o], vis[k, o] > 0.5
                pv, nv = m & v, m & ~v
                if not m.any():
                    continue
                txt = f"{NAMES[o]} rec {s[pv].mean():.2f}({pv.sum()})" if pv.any() else f"{NAMES[o]} rec -"
                txt += f" fa {s[nv].mean():.2f}({nv.sum()})" if nv.any() else ""
                sv = pv & s
                if sv.sum() >= 3:
                    tr = np.linalg.norm(d["pos"][k, o][sv], axis=-1)
                    rd = np.linalg.norm(pos[k, o][sv], axis=-1)
                    pe = np.linalg.norm(pos[k, o][sv] - d["pos"][k, o][sv], axis=-1)
                    txt += f" dist {np.median(rd - tr) * 100:+.1f}cm pos {np.median(pe) * 100:.1f}cm"
                    if o == 5:
                        b = (tr >= 0.4) & (tr < 0.6)
                        if b.any():
                            txt += f" [0.4-0.6m {np.median(rd[b] - tr[b]) * 100:+.1f}cm n={b.sum()}]"
                parts.append(txt)
            print(f"  run {run:>4}: " + " | ".join(parts))


if __name__ == "__main__":
    main()
