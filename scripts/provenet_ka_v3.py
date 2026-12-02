"""K-A v3 (ProveNet coupling, arm): the code with TIME CONTEXT. K-A v2 showed that a function of the written hand
cell alone stays at 0.91 on the never-practised side (true cells 0.96). The cube cell is always (7, 7) (the gaze rests
on the cube), so its 8 bits carry the PREVIOUS written hand cell instead:
    code = col | row << 4 | prev_col << 8 | prev_row << 12      (cells as written by the R3b encoder robot_handcell)
prev = the written cell one step earlier; at t = 0 or if the hand was out of view then, prev = the current cell.
0xFFFF = hand out of view now. Same R6 day transitions as K-A v1/v2; no true cell, no expert.
Output results/provenet/ka_v3_transitions.csv.
"""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from provenet_ka_v2 import write, NEAR  # noqa: E402
from netresearch.arm_plan import encoder_path  # noqa: E402
from netresearch.tasks.robot import data_path  # noqa: E402
from netresearch.train import load_checkpoint  # noqa: E402


def ctx_code(cur, prev):
    if cur[0] == 16 or cur[1] == 16:
        return 0xFFFF
    p = cur if prev is None or prev[0] == 16 or prev[1] == 16 else prev
    return int(cur[0]) | int(cur[1]) << 4 | int(p[0]) << 8 | int(p[1]) << 12


def main():
    root = data_path("r6day_s0_d1.npz").parent
    net = load_checkpoint("layer_s", "robot_handcell", 0, path=encoder_path("robot_handcell")).eval()
    out = Path(__file__).resolve().parents[1] / "results" / "provenet" / "ka_v3_transitions.csv"
    n, moved = 0, 0
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seed", "day", "episode", "t", "side", "code", "action", "next_code", "near_next", "success_end"])
        for seed in (0, 1):
            for day in (1, 2, 3, 4):
                d = np.load(root / f"r6day_s{seed}_d{day}.npz")
                E, T1 = d["obs"].shape[:2]
                wr = write(net, d["obs"].reshape(-1, *d["obs"].shape[2:])).reshape(E, T1, 2)
                near = d["dist"] < NEAR
                side = (d["dxy"][:, 0, 0] > 0).astype(int)
                for e in range(E):
                    codes = [ctx_code(wr[e, t], wr[e, t - 1] if t else None) for t in range(T1)]
                    for t in range(T1 - 1):
                        w.writerow([seed, day, e, t, side[e], codes[t], int(d["target"][e, t]), codes[t + 1],
                                    int(near[e, t + 1]), int(near[e, -1])])
                        n += 1
                        moved += codes[t] != 0xFFFF and (codes[t] & 0xFF) != (codes[t] >> 8)
    print("rows", n, "->", out, "| share of codes whose previous cell differs:", round(moved / n, 3))


if __name__ == "__main__":
    main()
