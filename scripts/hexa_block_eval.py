"""Held-out live blocks (2026-12-13, f06 / f09) for hexa_percept encoders: what ProveNet's weak spots need.

Per encoder, on the frames of the chosen runs with overhead truth (export_run, |dt| <= 150 ms):
  - visibility per object: recall on in-view, false alarms on out-of-view (trusted labels);
  - goal position error (median, goals in view);
  - green reported where yellow is in view and green is not (green -> yellow confusion), per run;
  - cans near a wall / goal (|y| > 0.25 or |x| > 0.5 on the table) in view: recall and median position error,
    vs the cans in the open;
  - home bins (code_h0 dist_bin, distance read by the range head) on the home phase, goals seen and in view.

    python scripts/hexa_block_eval.py --encoders v16a v17c v17e --series f06,f09 [--out results/hexa_block_eval.jsonl]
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
import hexa_overhead_export as ex  # noqa: E402
from hexa_range_eval import load_enc  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402
from netresearch.hexa_home import dist_bin  # noqa: E402

NAMES = ("red", "green", "blue", "yellow", "goalA", "goalB")


def frames(series):
    parts = [ex.export_run(st, st, 150.0) for se in series for st in ex.LATER[se].split()]
    D = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    D["m"] &= np.isfinite(D["pos"]).all(-1) & ~D["edge"]
    return D


def r3(x):
    return round(float(x), 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoders", nargs="+", required=True)
    ap.add_argument("--series", default="f06,f09")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    torch.set_num_threads(8)
    D = frames(a.series.split(","))
    print("frames", len(D["run"]), flush=True)
    ca = D["cans_abs"]
    wall = (np.abs(ca[..., 1]) > 0.25) | (np.abs(ca[..., 0]) > 0.5)          # [N,4], NaN -> False
    for tag in a.encoders:
        E, Rg = load_enc(tag)
        P, Vp, R = hp.rng_predict(E, Rg, D["fov"], D["per"], D["head"])
        V = Vp > 0.5
        row = {"encoder": tag, "series": a.series, "n": int(len(D["run"]))}
        row["vis"] = {nm: {"rec": r3(V[D["vis"][:, k] & D["m"][:, k], k].mean()) if (D["vis"][:, k] & D["m"][:, k]).any() else None,
                           "fa": r3(V[~D["vis"][:, k] & D["m"][:, k], k].mean())} for k, nm in enumerate(NAMES)}
        err = np.linalg.norm(P - D["pos"], axis=-1)
        g = D["vis"][:, 4:] & D["m"][:, 4:] & V[:, 4:]
        row["goal_err_med"] = r3(np.median(err[:, 4:][g]))
        conf = {}
        for u in np.unique(D["run"]):
            s = (D["run"] == u) & D["vis"][:, 3] & D["m"][:, 3] & ~D["vis"][:, 1] & D["m"][:, 1]
            if s.sum() >= 3:
                conf[str(u)] = [r3(V[s, 1].mean()), int(s.sum())]
        row["green_on_yellow"] = conf
        s = D["vis"][:, 3] & D["m"][:, 3] & ~D["vis"][:, 1] & D["m"][:, 1]
        row["green_on_yellow_all"] = [r3(V[s, 1].mean()), int(s.sum())]
        cv = D["vis"][:, :4] & D["pm"][:, :4]
        for nm, w in (("wall", wall), ("open", ~wall & np.isfinite(ca[..., 0]))):
            s = cv & w
            row[f"cans_{nm}"] = {"n": int(s.sum()), "rec": r3(V[:, :4][s].mean()),
                                 "err_med": r3(np.median(err[:, :4][s & V[:, :4]])) if (s & V[:, :4]).any() else None,
                                 "per_colour_rec": [r3(V[s[:, k], k].mean()) if s[:, k].any() else None for k in range(4)]}
        home = (D["phase"] == "home")[:, None] & D["vis"][:, 4:] & D["m"][:, 4:] & V[:, 4:]
        gd, rd = np.linalg.norm(D["pos"][:, 4:], axis=-1)[home], R["dist_cls"][:, 4:][home]
        row["home_bins"] = [r3(np.mean([dist_bin(x) == dist_bin(y) for x, y in zip(gd, rd)])), int(home.sum())]
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
