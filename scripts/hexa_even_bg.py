"""Two checks on the nets of the encoder comparison (2026-12-28), after the frozen scoring. Local only, scores only.

  bg    background test as in hexa_goal_bg_test.py, on the 12 test runs vd14 + vd15 for both fovea layouts: cells behind the
        table replaced (another frame's background / grey / noise) or the goal board covered with the table's colour; shift of
        the goal distance (range head) and of the goal bearing (position head) against the untouched picture
  thr   thresholds of "can in the pusher" per colour fixed on vd16 (smallest value >= 0.5 with at most 0.5 % false steps),
        applied to the 12 test runs, head straight; and how far the can really was in false yellow steps

    python scripts/hexa_even_bg.py --nets evA@0 evA@1 evB@0 evB@1 evC@0 evC@1 --out results/hexa_even_bg.json"""
import argparse, glob, json, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_even_score as S  # noqa: E402
import hexa_goal_bg_test as B  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

BINS = ((0.2, 0.35), (0.35, 0.5), (0.5, 0.7), (0.2, 0.5))


def load(runs, procs):
    F = [f for f in sorted(glob.glob(str(S.LV.RAW / "*.npz"))) if int(f[-14:-4]) in runs]
    assert len(F) == len(runs)
    with Pool(procs) as p:
        Q = p.map(S.one, F, chunksize=1)
    return {k: np.concatenate([q[k] for q in Q]) for k in Q[0]}


def background(D, nets):
    (wu, wv), (pu, pv) = B.cell_centres()
    eu, ev = np.meshgrid((np.arange(48) + .5) * 640 / 48, (np.arange(48) + .5) * 480 / 48)
    J, G, T = [], [], []
    for g in (4, 5):
        _, b = hp.cam_rel(D["pos"][:, g], D["head"][:, 0])
        r = np.linalg.norm(D["pos"][:, g], axis=-1)
        j = np.flatnonzero((np.abs(b) < 22) & (D["pos"][:, g, 0] > 0) & (r >= .2) & (r < .7))
        J.append(j), G.append(np.full(len(j), g)), T.append(r[j])
    J, G, T = map(np.concatenate, (J, G, T))
    X = {k: v[J] for k, v in D.items()}
    lab = lambda uv: np.stack([B.label_cells(uv, p[4], p[5], h[0], h[1]) for p, h in zip(X["pos"], X["head"])])
    M, perm, out = {"r": lab((wu, wv)), "u": lab((eu, ev)), "p": lab((pu, pv))}, np.random.default_rng(0).permutation(len(J)), {"n": len(J)}
    out["bg_share"] = {k: round(float((v == B.BG).mean()), 3) for k, v in M.items()}
    i = np.arange(len(J))
    for n in nets:
        ck = torch.load(hp.enc_path(*n.split("@")), map_location="cpu")
        k = "u" if ck.get("fov_key") == "fovea_u48" else "r"
        fk, pk = ("fov_ep", "per_ep") if "fov_key" not in ck else ("fov_u48" if k == "u" else "fov_r48", "per")
        res, base = {}, None
        for mode in ("base", "other", "grey", "noise", "cover"):
            rng, Y = np.random.default_rng(1), dict(X)
            if mode != "base":
                Y[fk] = B.perturb(X[fk], M[k], mode, rng, X[fk][perm], M[k][perm])
                Y[pk] = B.perturb(X[pk], M["p"], mode, rng, X[pk][perm], M["p"][perm])
            P = S.net(n, Y)
            q = P["pos"][i, G]
            d, b, v = np.exp(P["ld"][i, G]), np.degrees(np.arctan2(q[:, 1], q[:, 0])), 1 / (1 + np.exp(-P["p"][i, G]))
            base = base or (d, b)
            res[mode] = {}
            for lo, hi in BINS:
                m = (T >= lo) & (T < hi)
                res[mode][f"{lo}-{hi}"] = {
                    "n": int(m.sum()), "shift_cm": round(100 * float(np.median(np.abs(d - base[0])[m])), 1),
                    "err_cm": round(100 * float(np.median(np.abs(d - T)[m])), 1),
                    "shift_deg": round(float(np.median(np.abs((b - base[1] + 180) % 360 - 180)[m])), 1),
                    "unseen%": round(100 * float((v[m] < .5).mean()), 1)}
        out[n] = res
    return out


def thresholds(D, V, nets):
    out = {}
    for n in ["v17s@0"] + nets:
        pv, pd, row = S.net(n, V)["cip"], S.net(n, D)["cip"], {}
        st = np.abs(D["pan_cmd"]) < 2
        for k, c in enumerate(S.COL):
            neg = np.sort(pv[~V["cip"][:, k] & V["cans_ok"][:, k], k])[::-1]
            th = max(.5, float(np.nextafter(neg[int(.005 * len(neg))], 2)))
            i, j = D["cip"][:, k] & D["cans_ok"][:, k], ~D["cip"][:, k] & D["cans_ok"][:, k]
            row[c] = {"thr": round(th, 3), "found%": round(100 * float((pd[i & st, k] >= th).mean()), 1),
                      "false%": round(100 * float((pd[j, k] >= th).mean()), 2)}
            if c == "yellow":
                r, a = np.hypot(*D["pos"][:, 3].T), pd[:, 3] >= .5
                row["false_yellow_.5"] = {"steps": int((j & a).sum()), "runs": int(len(np.unique(D["run"][j & a]))),
                                          "dist_cm": [round(100 * float(x), 1) for x in np.quantile(r[j & a], [0, .25, .5, .75, 1])] if (j & a).any() else None,
                                          "true_in_pusher_dist_cm": [round(100 * float(x), 1) for x in np.quantile(r[i], [.05, .5, .95])],
                                          "within_16cm%": round(100 * float((r[j & a] < .16).mean()), 1) if (j & a).any() else None}
        out[n] = row
    y0 = out["v17s@0"]
    for t in sorted({n.split("@")[0] for n in nets}):
        m = lambda c, w: float(np.mean([out[n][c][w] for n in nets if n.startswith(t + "@")]))
        out["rule " + t] = {"yellow": round(m("yellow", "found%"), 1), "yellow_false%": round(m("yellow", "false%"), 2),
                            "others": {c: round(m(c, "found%"), 1) for c in S.COL[:3]}}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nets", nargs="+", required=True)
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(4)
    D, V = load(S.TEST, a.procs), load(S.VD16, a.procs)
    out = {"background": background(D, ["v18c@1", "v17s@0"] + a.nets), "thresholds": thresholds(D, V, a.nets)}
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    for k, v in out.items():
        for n, r in v.items():
            print(k, n, json.dumps(r))


if __name__ == "__main__":
    main()
