"""K-A v2 (ProveNet coupling, arm): the R6 day transitions as in K-A v1, but with the hand cell WRITTEN by our nets
instead of the simulator's true cell (K1 at the arm showed: the cell is not unambiguous in the image, so the program
should be synthesized on the codes our perception actually writes).

Writers (none of them trained on the R6 day frames, so the codes are out of sample as in live play):
    code_enc   the R3b broad-perception encoder robot_handcell (the one of the K-A v0/v1 live runs, tablenet)
    code_long  the K1 writer robot_handwriter_long_s0 (50 000 updates on the reachseq training frames)
The cube cell is taken from the simulator as in live play (the gaze rests on the cube); 0xFFFF = hand out of view
(written column or row 16). Output results/provenet/ka_v2_transitions.csv; agreement with the true cell on stdout.
"""
import csv
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netresearch.arm_plan import encoder_path  # noqa: E402
from netresearch.tasks.robot import data_path  # noqa: E402
from netresearch.train import load_checkpoint  # noqa: E402

NEAR = 0.015


@torch.no_grad()
def write(net, frames):
    out = []
    for i in range(0, len(frames), 2048):
        x = torch.from_numpy(frames[i:i + 2048].astype(np.float32) / 255.0)
        lg, _ = net(x, net.init_state(len(x)))
        out.append(np.stack([lg[:, :17].argmax(-1).numpy(), lg[:, 17:34].argmax(-1).numpy()], -1))
    return np.concatenate(out)


def code(c, cube):
    return 0xFFFF if c[0] == 16 or c[1] == 16 else int(c[0]) | int(c[1]) << 4 | int(cube[0]) << 8 | int(cube[1]) << 12


def main():
    root = data_path("r6day_s0_d1.npz").parent
    nets = {"code_enc": load_checkpoint("layer_s", "robot_handcell", 0, path=encoder_path("robot_handcell")).eval(),
            "code_long": load_checkpoint("layer_s", "robot_handcell", 0,
                                         path=root / "robot_handwriter_long_s0.pt").eval()}
    out = Path(__file__).resolve().parents[1] / "results" / "provenet" / "ka_v2_transitions.csv"
    agree = {k: [] for k in nets}
    n = 0
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        cols = ["seed", "day", "episode", "t", "side"]
        for k in nets:
            cols += [k, "next_" + k]
        w.writerow(cols + ["action", "near_next", "success_end"])
        for seed in (0, 1):
            for day in (1, 2, 3, 4):
                d = np.load(root / f"r6day_s{seed}_d{day}.npz")
                E, T1 = d["obs"].shape[:2]
                frames = d["obs"].reshape(-1, *d["obs"].shape[2:])
                cells = d["cells"]
                wr = {k: write(m, frames).reshape(E, T1, 2) for k, m in nets.items()}
                true_out = cells[..., 0] < 0
                for k in nets:
                    tc = np.where(true_out, 16, cells[..., 0]); tr = np.where(true_out, 16, cells[..., 1])
                    agree[k].append(((wr[k][..., 0] == tc) & (wr[k][..., 1] == tr)).reshape(-1))
                near = d["dist"] < NEAR
                side = (d["dxy"][:, 0, 0] > 0).astype(int)
                act = d["target"]
                for e in range(E):
                    cube = cells[e, 0, 2:4]
                    codes = {k: [code(wr[k][e, t], cube) for t in range(T1)] for k in nets}
                    for t in range(T1 - 1):
                        row = [seed, day, e, t, side[e]]
                        for k in nets:
                            row += [codes[k][t], codes[k][t + 1]]
                        w.writerow(row + [int(act[e, t]), int(near[e, t + 1]), int(near[e, -1])])
                        n += 1
    print("rows", n, "->", out)
    for k, v in agree.items():
        print(k, "exact cell agreement with the simulator on the R6 day frames:", round(float(np.concatenate(v).mean()), 4))


if __name__ == "__main__":
    main()
