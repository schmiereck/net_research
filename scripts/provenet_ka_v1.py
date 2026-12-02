"""K-A v1 (ProveNet coupling, arm): the R6 day experience as discrete transitions for ProveNet.

Source: <share>/data/robot/r6day_s<seed>_d<day>.npz (rdf_thalamus_sml netresearch_live_arm.py --record, format reachseq):
the system's own acting by day (distilled player D + 30 % random actions), start positions of both sides.
One row per step t -> t+1. Only what our system itself had: the cell code before and after, its own action, and the
success bit (hand closer than 1.5 cm to the cube = the perceptual success event S of R6). No expert action, no metric
distance. Output results/provenet/ka_v1_transitions.csv (+ a short summary on stdout).
"""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netresearch.tasks.robot import data_path  # noqa: E402

NEAR = 0.015


def code(c):
    ch, rh, co, ro = (int(x) for x in c)
    return 0xFFFF if ch < 0 else ch | rh << 4 | co << 8 | ro << 12


def main():
    root = data_path("r6day_s0_d1.npz").parent
    out = Path(__file__).resolve().parents[1] / "results" / "provenet" / "ka_v1_transitions.csv"
    n_rows, stats = 0, {}
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seed", "day", "episode", "t", "side", "code", "action", "next_code", "near_next", "success_end"])
        for seed in (0, 1):
            for day in (1, 2, 3, 4):
                d = np.load(root / f"r6day_s{seed}_d{day}.npz")
                cells, act, dist, dxy = d["cells"], d["target"], d["dist"], d["dxy"]
                near = dist < NEAR
                side = (dxy[:, 0, 0] > 0).astype(int)          # 1 = hand starts left of the cube (held side)
                T = act.shape[1]
                for e in range(len(act)):
                    for t in range(T):
                        w.writerow([seed, day, e, t, side[e], code(cells[e, t]), int(act[e, t]),
                                    code(cells[e, t + 1]), int(near[e, t + 1]), int(near[e, -1])])
                n_rows += len(act) * T
                for s in (0, 1):
                    m = side == s
                    stats[(seed, day, s)] = (int(m.sum()), round(float(near[m, -1].mean()), 3))
    print("rows", n_rows, "->", out)
    for (seed, day, s), (n, succ) in sorted(stats.items()):
        print(f"seed {seed} day {day} side {s}: episodes {n}, success_end {succ}")


if __name__ == "__main__":
    main()
