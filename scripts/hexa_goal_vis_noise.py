"""Goal sightings of the error model (hexa_obsv2_noise.py), split by the confidence of the net: 0.5 to 0.9 and from 0.9 on. Question of
HighLevel 2026-12-29: GyroPose moves the pose only from 0.9 on (HexaPush 9053827). Same live runs, nets and formulas; nothing trained, no
noise file written.     python scripts/hexa_goal_vis_noise.py --out results/hexa_goal_vis_noise.json"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hexa_obsv2_noise as Q  # noqa: E402
from netresearch import hexa_bearing as B, hexa_percept as hp, hexa_res as R  # noqa: E402


def rows():
    """per straight step and goal: run*10+goal, step, goal, p, true bearing, true range, reported bearing, reported range, in view, can held"""
    keep, sig = [], torch.sigmoid                                # load() keeps only p > 0.5; the p are caught on the way
    torch.sigmoid = lambda x: (keep.append(sig(x).numpy()), sig(x))[1]
    try:
        L = Q.load(argparse.Namespace(enc="v18c@1", bear="b1@0", last_learned=1798101895, cip_after=1798025531, until=1798413317))
    finally:
        torch.sigmoid = sig
    P, S = np.concatenate([p for p in keep if p.ndim == 2 and p.shape[1] == 6]), []
    L = [D for D in L if "vis" in D]
    assert len(P) == sum(len(D["ok"]) for D in L)
    for D in L:
        T = len(D["ok"]); p, P = P[:T], P[T:]
        assert ((p > .5) == D["vis"]).all()
        v = R.labels(D["true"], np.stack([D["pan"], np.zeros(T)], -1))[2]
        for t in np.flatnonzero(D["ok"] & (np.abs(D["pan"]) < 7.5)):
            for i in (4, 5):
                x, y = D["true"][t, i]
                S.append((D["run"] * 10 + i, t, i, p[t, i], np.degrees(np.arctan2(y, x)), np.hypot(x, y), D["bear"][t, i], D["dist"][t, i], v[t, i], D["cip"][t].any()))
    S = np.array(S, float)
    return S[np.lexsort((S[:, 1], S[:, 0]))], len(L)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="results/hexa_goal_vis_noise.json"); a = ap.parse_args()
    torch.set_num_threads(4)
    S, n = rows(); out = {"runs": n}
    for name, lo, hi in (("from 0.5 (noise file)", .5, 2), ("0.5 to 0.9", .5, .9), ("from 0.9", .9, 2)):
        W = S.copy(); W[:, 3] = (S[:, 3] > lo) & (S[:, 3] < hi) if lo == .5 else S[:, 3] >= lo
        o = out[name] = {}
        for h, c in ((0, "no_can"), (1, "with_can")):
            for k, r0, r1 in Q.GOAL:
                q = W[(W[:, 8] > 0) & (W[:, 9] == h) & (W[:, 5] >= r0) & (W[:, 5] < r1)]
                o[f"{c} {k}"] = {"seen": int(q[:, 3].sum()), **Q.sight(q)}
            for i, g in ((4, "A"), (5, "B")):
                q = W[(W[:, 8] == 0) & (W[:, 9] == h) & (W[:, 2] == i)]
                o[f"{c} false {g}"] = {"seen": int(q[:, 3].sum()), **Q.false(q)}
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    for name in out:
        if name != "runs":
            print("\n" + name)
            for k, v in out[name].items():
                b, r = v.get("bearing_deg", {}), v.get("range", {})
                print(f"  {k:18} n {v['n']:5} seen {v['seen']:5} p {v.get('p_seen', v.get('p'))} | " + (f"after seen/missed {v.get('p_seen_after_seen')}/{v.get('p_seen_after_missed')} | bearing scale {b['scale']} sd {b['sd']} gross {b['p_gross']} run {b['run_bias_sd']} | range ratio {r['ratio']} sd {r['sd']} p90 {r['p90']} run {r['run_sd']}" if b else ""))


if __name__ == "__main__":
    main()
