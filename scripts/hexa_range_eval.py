"""Distance and colour-free can check of hexa_percept encoders on live frames with overhead truth (v16, 2026-12-11).

For the chosen series of an overhead export (default: d07, d08 = unseen by v16) and each encoder:
  - per object in view and trusted: the distance robot centre -> object as read from the position head ("pos") and,
    with a range head, from the distance bins ("cls") and the foot elevation ("geo"): p10 / median / p90 per GT bin
    and the median absolute error (range_table in netresearch/hexa_percept.py);
  - ProveNet's reading (HexaPush tools/range_cal.py): only where the encoder reports the object (vis > 0.5) and its
    bearing agrees with the truth within 20 deg; median per GT bin;
  - visibility per object: recall on in-view, false alarms on out-of-view (trusted labels);
  - colour-free bins (range head): recall / false alarms by bearing bin, any colour.

    python scripts/hexa_range_eval.py --encoders v14 v16a v16b [--series d07,d08] [--ov real_overhead_v10.npz]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netresearch import hexa_percept as hp  # noqa: E402

BINS = ((0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0), (1.0, 1.3))


def load_enc(tag, seed=0):
    ck = torch.load(hp.enc_path(tag, seed), map_location="cpu")
    E = hp.Encoder()
    E.load_state_dict(ck["state_dict"])
    E.eval()
    Rg = None
    if "rng_head" in ck:
        Rg = hp.RangeHead()
        Rg.load_state_dict(ck["rng_head"])
        Rg.eval()
    return E, Rg


def provenet_style(P, Vp, gt_pos, M, sl):
    """Encoder reports the object (vis > 0.5) and the bearing agrees within 20 deg: median of its distance per GT bin."""
    bp = np.degrees(np.arctan2(P[..., 1], P[..., 0]))
    bg = np.degrees(np.arctan2(gt_pos[..., 1], gt_pos[..., 0]))
    ok = (Vp > 0.5) & M & (np.abs((bp - bg + 180) % 360 - 180) < 20)
    ok = ok[:, sl]
    g, x = np.linalg.norm(gt_pos, axis=-1)[:, sl][ok], np.linalg.norm(P, axis=-1)[:, sl][ok]
    out = {"n": int(len(g))}
    for lo, hi in BINS + ((1.3, 1.6),):
        m = (g >= lo) & (g < hi)
        if m.sum() >= 5:
            out[f"{lo}-{hi}"] = [round(float(q), 2) for q in np.percentile(x[m], [10, 50, 90])] + [int(m.sum())]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoders", nargs="+", required=True)
    ap.add_argument("--series", default="d07,d08")
    ap.add_argument("--ov", default="real_overhead_v10.npz")
    ap.add_argument("--out", default=None, help="append one json line per encoder")
    a = ap.parse_args()
    torch.set_num_threads(8)
    O = hp.load_overhead(a.ov, a.series.split(","))
    print("frames", len(O["m"]), flush=True)
    L = hp.rng_labels(O["pos"], O["vis"], O["m"], O["head"])
    for tag in a.encoders:
        E, Rg = load_enc(tag)
        if Rg is None:
            Rg_dummy = hp.RangeHead().eval()                 # only to share rng_predict; its outputs are not reported
            P, Vp, R = hp.rng_predict(E, Rg_dummy, O["fov"], O["per"], O["head"])
        else:
            P, Vp, R = hp.rng_predict(E, Rg, O["fov"], O["per"], O["head"])
        row = {"encoder": tag, "series": a.series, "n": int(len(O["m"]))}
        tab = hp.range_table(P, R, L, O["vis"], O["m"])
        if Rg is None:
            tab = {k: {kk: vv for kk, vv in v.items() if not kk.startswith(("cls", "geo", "mae_cls", "mae_geo"))}
                   for k, v in tab.items() if k != "any"}
        row["range"] = tab
        row["provenet"] = {"cans": provenet_style(P, Vp, O["pos"], O["m"], slice(0, 4)),
                           "goals": provenet_style(P, Vp, O["pos"], O["m"], slice(4, 6))}
        vis = {}
        for k, nm in enumerate(("red", "green", "blue", "yellow", "goalA", "goalB")):
            t, m, p = O["vis"][:, k], O["m"][:, k], Vp[:, k] > 0.5
            vis[nm] = {"rec": round(float(p[t & m].mean()), 3) if (t & m).any() else None,
                       "fa": round(float(p[~t & m].mean()), 3) if (~t & m).any() else None}
        row["vis"] = vis
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
