"""One factor for the goal bearings of b1, over all distances (request HighLevel 2026-12-27). Fit only on live runs before vd14
that b1 never learned from; test on vd14 + vd15. Sightings as GyroPose takes them: v18c@1 says visible, head turned at most
7.5 deg, not further off than the gate would let through (30 deg). b1 is computed again from the stored fovea; the factor acts
on the bearing relative to the head. Diagnosis without forecast; local, scores only.

    A  least squares of the truth on the reading: best single guess of the truth from a reading (fixed as main value)
    B  least squares of the reading on the truth, inverted: reading unbiased for a given truth (what a filter assumes)
Uncertainty: bootstrap over runs.

    python scripts/hexa_b1_factor.py --out results/hexa_b1_factor.json"""
import argparse, glob, json, sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from netresearch import hexa_bearing as B, hexa_percept as hp  # noqa: E402

GOALS = np.array([[-.75, 0], [.75, 0]])
VD14 = 1798368952


def fa(t, p, r=None):
    return float((t * p).sum() / (p * p).sum())


def fb(t, p, r=None):
    return float((t * t).sum() / (t * p).sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    ap.add_argument("--test-from", type=int, default=VD14, help="first test run; the fit always takes the runs before vd14")
    a = ap.parse_args()
    torch.set_num_threads(6)
    with np.load(hp.share_dir() / "bearing_v1.npz") as z:
        live, split, run = z["live"], z["split"], z["run"]
    learned, first = set(run[live & (split < 2)].tolist()), int(run[live].min())
    net, name = B.load_head("b1@0")
    assert str(name) == "v18c@1", name
    enc = hp.Encoder()
    enc.load_state_dict(torch.load(hp.enc_path("v18c", 1), map_location="cpu")["state_dict"])
    enc.eval()
    X, chk = [], []
    for f in sorted(glob.glob(str(ROOT.parent / "HexaPush" / "data" / "episodes" / "live_fsm" / "live_fsm_live_*.npz"))):
        st = int(f[:-4].split("_")[-1])
        if st < first or st in learned:
            continue
        z = np.load(f, allow_pickle=True)
        if "gt_robot_xy_yaw" not in z.files or bool(z["dry_run"]):
            continue
        ok = z["gt_valid"].astype(bool) & (np.abs(z["gt_dt_ms"]) <= 60)
        head = hp.live_head(np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32))
        ok &= np.abs(head[:, 0]) <= 7.5
        if not ok.any():
            continue
        fov, per, h = torch.from_numpy(z["fovea_rgb"][ok]), torch.from_numpy(z["periph_rgb"][ok]), torch.from_numpy(head[ok])
        with torch.no_grad():
            vis = torch.sigmoid(enc(fov, per, h)[2]).numpy()[:, 4:6]
        rep = B.predict(enc, net, z["fovea_rgb"][ok], z["periph_rgb"][ok], head[ok])[0][:, 4:6]
        if "percept_bearing" in z.files and "b1@0" == str(z["bearing_head"] if "bearing_head" in z.files else "b1@0"):
            r = z["percept_bearing"][ok, 0, 4:6]
            q = np.isfinite(r)
            if q.any():
                chk.append(np.abs(r - rep)[q])
        g, cip = z["gt_robot_xy_yaw"][ok].astype(float), z["gt_can_in_pusher"][ok].any(1)
        for t in range(len(g)):
            for j, p in enumerate(hp.to_robot(GOALS, g[t])):
                tr = (np.degrees(np.arctan2(p[1], p[0])) - head[ok][t, 0] + 180) % 360 - 180
                if vis[t, j] > 0.5 and abs(tr - (rep[t, j] - head[ok][t, 0])) < 30:
                    X.append((st, tr, rep[t, j] - head[ok][t, 0], np.hypot(*p), cip[t]))
    X = np.array(X, float)
    X = X[(X[:, 0] < VD14) | (X[:, 0] >= a.test_from)]
    old = X[:, 0] < VD14
    chk = np.concatenate(chk)
    res = {"b1_recomputed_vs_recorded_deg_med_p99": [float(np.median(chk)), float(np.quantile(chk, .99))],
           "fit": {"runs": len(set(X[old, 0])), "sightings": int(old.sum())}, "test": {"runs": len(set(X[~old, 0])), "sightings": int((~old).sum())}}
    rng = np.random.default_rng(0)
    for nm, s in (("fit", old), ("test", ~old)):
        u = sorted(set(X[s, 0]))
        per_run = {r: X[s & (X[:, 0] == r)] for r in u}
        bs = np.array([[fa(q[:, 1], q[:, 2]), fb(q[:, 1], q[:, 2])] for q in (np.concatenate([per_run[u[i]] for i in rng.integers(0, len(u), len(u))]) for _ in range(2000))])
        for i, (k, fn) in enumerate((("A", fa), ("B", fb))):
            res[nm][k] = [round(fn(X[s, 1], X[s, 2]), 3)] + [round(float(q), 3) for q in np.quantile(bs[:, i], [.025, .975])]
        for lab, q in (("<30", X[:, 3] < .3), ("30-60", (X[:, 3] >= .3) & (X[:, 3] < .6)), (">60", X[:, 3] >= .6), ("can", X[:, 4] > 0), ("no_can", X[:, 4] == 0)):
            res[nm]["A_" + lab] = [round(fa(X[s & q, 1], X[s & q, 2]), 2), int((s & q).sum())]
    far = (("<30", X[:, 3] < .3), ("30-60", (X[:, 3] >= .3) & (X[:, 3] < .6)), (">60", X[:, 3] >= .6), ("all", X[:, 3] > 0))
    kc = None
    for nm, s in (("fit", old), ("test", ~old)):              # is it the distance or the can in the pusher?
        for c in (1, 0):
            q = s & (X[:, 4] == c)
            u = sorted(set(X[q, 0]))
            pr = {r: X[q & (X[:, 0] == r)] for r in u}
            b = [(lambda w: fa(w[:, 1], w[:, 2]))(np.concatenate([pr[u[i]] for i in rng.integers(0, len(u), len(u))])) for _ in range(2000)]
            row = {lab: [round(fa(X[q & d, 1], X[q & d, 2]), 2), int((q & d).sum())] for lab, d in far}
            row["all_ci95"] = [round(float(v), 2) for v in np.quantile(b, [.025, .975])]
            row["runs"] = len(u)
            if nm == "fit" and c == 1:
                kc = fa(X[q, 1], X[q, 2])
            if c == 1:                                        # factor of the fit runs, only while a can is in the pusher
                for lab, d in far:
                    row["err_med_p90_rms_" + lab] = {k: [round(float(v), 2) for v in (*np.quantile(np.abs(X[q & d, 1] - f * X[q & d, 2]), [.5, .9]),
                                                     np.sqrt(np.mean((X[q & d, 1] - f * X[q & d, 2]) ** 2)))] for k, f in (("1", 1.0), ("can %.2f" % kc, kc))}
            res[nm]["with_can" if c else "without_can"] = row
    K = {"1": 1.0, "A": res["fit"]["A"][0], "B": res["fit"]["B"][0], "1.15": 1.15}
    for nm, s in (("fit", old), ("test", ~old)):
        for lab, q in (("all", X[:, 3] > 0), ("<30", X[:, 3] < .3), ("30-60", (X[:, 3] >= .3) & (X[:, 3] < .6)), (">60", X[:, 3] >= .6)):
            res[nm]["err_med_p90_rms_" + lab] = {k: [round(float(v), 2) for v in (*np.quantile(np.abs(X[s & q, 1] - f * X[s & q, 2]), [.5, .9]),
                                                 np.sqrt(np.mean((X[s & q, 1] - f * X[s & q, 2]) ** 2)))] for k, f in K.items()}
    print(json.dumps(res, indent=1))
    if a.out:
        Path(ROOT / a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
