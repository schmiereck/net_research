"""Discrete batches for the joint experiments with ProveNet (PLAN_TRAINER "Kopplung mit ProveNet", K-A / K-B).

    python scripts/provenet_batch.py [--out results/provenet]

Writes CSV files (plain text, no NetResearch code needed to read them) plus SPEC.md:

A0  arm_codes_{train,test}.csv   one row per frame of the arm export reachseq (MuJoCo, overview camera fovea)
      code    uint16 = hand_col | hand_row << 4 | cube_col << 8 | cube_row << 12   (cells 0..15 of the 16 x 16 fovea;
              the gaze is centred on the cube, so cube = (7, 7) here; 0xFFFF = hand out of view)
      action  expert step 0..8 (0 stay, k = 1.5 cm towards (k - 1) * 45 degrees in WORLD x, y; from the metric
              offset, not from the cells: the cells are a quantization, so a code may map to more than one action)
      side    0 = hand on the practised side (right of the cube), 1 = held-out side (left; never in our wake training)
    arm_ceiling.json  the best any function code -> action can reach (majority action per code), per split and side
B0  cg_positions_{train,test}.csv one row per position of Capture-Go 5 x 5 (own games: expert depth 3 mixed with
      40 % random legal moves, random opponent); bitboards with point p = row * 5 + col at bit p
      me, op      25-bit masks, `me` is the side to move
      legal       25-bit mask of the legal moves of `me` (suicide without capture is illegal)
      cap         25-bit mask of the moves of `me` that capture at once (the game is then won)
      reply_cap   25 masks (one per point a; 0 where a is illegal): the opponent's capturing answers after me plays a
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from netresearch.cg_latent import EPS
from netresearch.tasks.games.capturego import EXPERT_DEPTH, N, CaptureGoNumRand, atari_points, best_move, legal, play
from netresearch.tasks.robot import SIDE_MARGIN, load_reachseq, reach_dir

ROOT = Path(__file__).resolve().parents[1]


def arm(out):
    ceil = {}
    for split in ("train", "test"):
        d = load_reachseq(split)
        c = d["cells"].reshape(-1, 4).astype(np.int64)
        out_of_view = c[:, 0] < 0                                 # hand farther than 2 cells outside the fovea
        assert c[~out_of_view].min() >= 0 and c.max() <= 15
        code = np.where(out_of_view, 0xFFFF, c[:, 0] | c[:, 1] << 4 | c[:, 2] << 8 | c[:, 3] << 12)
        dxy = d["dxy"].reshape(-1, 2)
        act = reach_dir(dxy)
        side = (dxy[:, 0] > SIDE_MARGIN).astype(np.int64)        # dxy = cube - grasp: x > margin = hand left of cube
        with (out / f"arm_codes_{split}.csv").open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["code", "action", "side"])
            w.writerows(zip(code.tolist(), act.tolist(), side.tolist()))
        per = defaultdict(Counter)
        for k, a in zip(code.tolist(), act.tolist()):
            per[k][a] += 1
        best = {k: v.most_common(1)[0][0] for k, v in per.items()}
        hit = np.array([best[k] == a for k, a in zip(code.tolist(), act.tolist())])
        ceil[split] = {"frames": int(len(code)), "codes": len(per),
                       "ceiling_all": float(hit.mean()),
                       "ceiling_practised": float(hit[side == 0].mean()),
                       "ceiling_held": float(hit[side == 1].mean()),
                       "held_share": float(side.mean())}
    (out / "arm_ceiling.json").write_text(json.dumps(ceil, indent=1), encoding="utf-8")
    print("arm", ceil)


def capturego(out, n_train, n_test):
    for split, n, seed in (("train", n_train, 11), ("test", n_test, 12)):
        rows = []
        rng = np.random.default_rng(seed)                 # the same game generator as cg_latent.games, bitboards kept
        for _ in range(n):
            g = CaptureGoNumRand(np.random.default_rng(rng.integers(1 << 31)))
            g.reset()
            for _ in range(g.max_steps):
                me, op = g.me, g.op
                lg = legal(me, op)
                lmask = sum(1 << p for p in lg)
                cap = atari_points(me, op)
                rep = []
                for a in range(N * N):
                    r = play(me, op, a) if (lmask >> a) & 1 else None
                    rep.append(0 if r is None or r[2] else atari_points(r[1], r[0]))
                rows.append([me, op, lmask, cap] + rep)
                p = int(rng.choice(lg)) if rng.random() < EPS else best_move(me, op, EXPERT_DEPTH)
                _, done = g.step(g.actions[p])
                if done:
                    break
        with (out / f"cg_positions_{split}.csv").open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["me", "op", "legal", "cap"] + [f"reply_cap_{a}" for a in range(N * N)])
            w.writerows(rows)
        print("capturego", split, len(rows), "positions")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "results" / "provenet"))
    ap.add_argument("--games", type=int, nargs=2, default=[300, 100])
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    arm(out)
    capturego(out, *a.games)


if __name__ == "__main__":
    main()
