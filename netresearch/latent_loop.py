"""Phase F, stage 2a: the closed gaze loop on stored camera images (PLAN_TRAINER Phase F, "Plan Stufe 2").

Offline, the latent sleep runs (latent_sleep.py) score single gaze commands on fixed images. Here the command
moves the gaze, through the miscalibrated device, and the fovea is sampled again from the camera image
(tasks/fovea.py, bit-exact to the export) for the next step, as the live loop in MuJoCo would do it. Scenes: the
test file gazemulti_test_img.npz (red, green and blue cube in view; not used for training anything), the stored
gaze as the start. Measured as finds_loop_eval: after each step, is the gaze at most one cell from the red cube;
a gaze that leaves the image ends the run (all later steps count as missed). Split by where the red cube lay at
the start: the seen half (dx >= 0) and the held-out half (dx < 0) of --holdout.

The device as a plant: the device maps the wanted step d to the command c = D(d) (tasks/servo.py DEVICES, wrapped
as in the step code); a command c moves the gaze by the smallest |d| with D(d) = c, else by the smallest |d| with
D(d) nearest to c (flipx, swap, rot90, offx: exact inverses; strong: c -> 2c; weak: c -> fix(c / 2), 7 -> 4).
Used from latent_sleep.py --loop; `python -m netresearch.latent_loop check` prints the oracle and the plants.
"""
import sys
from pathlib import Path

import numpy as np
import torch

from .tasks import fovea as fv

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "data" / "robot" / "gazemulti_test_img.npz"
T_LOOP = 3
_scenes = {}
_plants = {}


def wrap(v):
    return (np.asarray(v, np.int64) + 8) % 16 - 8


def plant(device):
    """-> table [16, 16, 2]: command (cx + 8, cy + 8) -> gaze move (dx, dy)."""
    if device not in _plants:
        from .tasks.servo import DEVICES
        g = np.stack(np.meshgrid(np.arange(-8, 8), np.arange(-8, 8), indexing="ij"), -1).reshape(-1, 2)
        cx, cy = DEVICES[device](g[:, 0], g[:, 1])
        c = np.stack([wrap(cx), wrap(cy)], -1)
        size = np.abs(g).sum(1)
        P = np.zeros((16, 16, 2), np.int64)
        for a in range(-8, 8):
            for b in range(-8, 8):
                miss = np.abs(c - [a, b]).sum(1)
                P[a + 8, b + 8] = g[np.lexsort((size, miss))[0]]
        _plants[device] = P
    return _plants[device]


def scenes(n):
    if n not in _scenes:
        with np.load(FILE) as z:
            _scenes[n] = (z["img"][:n], z["gaze"][:n].astype(float), z["pos"][:n])
    return _scenes[n]


def inside(g):
    return 0 <= g[0] < fv.RES and 0 <= g[1] < fv.RES


@torch.no_grad()
def run(policy, device, n=300, steps=T_LOOP):
    """policy(views uint8 [m, 3, 16, 16]) -> commands [m, 2] (or the string "oracle").
    -> {"near": [steps] all, "near_seen": [...], "near_held": [...], "out": share that left the image}."""
    imgs, gazes, poss = scenes(n)
    P = plant(device)
    sats = [fv.integral(im) for im in imgs]
    gaze = gazes.copy()
    red0 = np.array([fv.nearest_cell(gaze[i], poss[i][0])[:2] for i in range(n)])
    held = red0[:, 0] < 0
    out = np.zeros(n, bool)
    near = np.zeros((n, steps), bool)
    from .tasks.servo import DEVICES
    for t in range(steps):
        if isinstance(policy, str):                          # oracle: the device applied to the true step
            st = np.array([fv.nearest_cell(gaze[i], poss[i][0])[:2] for i in range(n)])
            cx, cy = DEVICES[device](st[:, 0], st[:, 1])
            cmd = np.stack([wrap(cx), wrap(cy)], -1)
        else:
            views = np.stack([fv.sample(sats[i], gaze[i]) for i in range(n)])
            cmd = np.asarray(policy(views), np.int64)
        mv = P[cmd[:, 0] + 8, cmd[:, 1] + 8]
        for i in range(n):
            if out[i]:
                continue
            g = fv.shift(gaze[i], int(mv[i, 0]), int(mv[i, 1]))
            if inside(g):
                gaze[i] = g
            else:
                out[i] = True
            dx, dy, _ = fv.nearest_cell(gaze[i], poss[i][0])
            near[i, t] = max(abs(dx), abs(dy)) <= 1 and not out[i]
    r = lambda m: [round(float(x), 4) for x in near[m].mean(0)]
    return {"near": r(np.ones(n, bool)), "near_seen": r(~held), "near_held": r(held), "out": round(float(out.mean()), 4),
            "n": n, "n_held": int(held.sum())}


def net_policy(model, spec):
    """A gaze policy from a (hooked) net: one image step per view, decoded step."""
    from .tasks.servo import decode_step
    from .train import run_sequence

    @torch.no_grad()
    def pol(views):
        x = torch.from_numpy(views.astype(np.float32) / 255.0)[None]
        was = model.training
        model.eval()
        lg, _ = run_sequence(model, x)
        model.train(was)
        return decode_step(lg[0][:, spec.out_slice].numpy(), spec)
    return pol


def main():
    if sys.argv[1:] != ["check"]:
        sys.exit("usage: python -m netresearch.latent_loop check")
    for d in ["flipx", "swap", "rot90", "strong", "weak", "offx"]:
        P = plant(d)
        print(d, "plant(c=(1, 0)) =", P[9, 8].tolist(), "plant(c=(3, 0)) =", P[11, 8].tolist(),
              "oracle", run("oracle", d, n=300))


if __name__ == "__main__":
    main()
