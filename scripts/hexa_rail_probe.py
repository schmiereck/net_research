"""Pre-check (HighLevel / user idea 2026-12-23, no training of encoder or E3a): is the rail angle already in the v18c@1
latent? Linear (ridge) probe on the 128-d latent (e3a cache) for the camera yaw modulo 90 deg (targets cos / sin of
4 * yaw) and the distance to the rail along the viewing direction. Head straight only (|commanded pan| < 7.5 deg, camera
yaw = robot yaw), overhead / sim truth.

Background control (all live runs are in the same room, a probe could learn the room): the sim stack episodes have a
random room per scene (wall colours / textures, furniture, clutter outside the rails). Directions:
  live->live   live runs before vd1 -> vd1-vd3
  sim->live    sim train scenes -> vd1-vd3 and -> live before vd1
  live->sim    live before vd1 -> sim validation scenes (113-115, 306)
  sim->sim     sim train scenes -> sim validation scenes
Only what holds in sim->live and live->sim counts as rail (not room).
Test splits: all / no goal / no goal + turning (previous action a turn) / no goal + can in the pusher / no goal +
turning + can in the pusher. Angle error (mod 90, deg): median, p90, share > 25 deg (chance: median 22.5, > 25: 44 %);
distance error (cm): median, p90.

    python scripts/hexa_rail_probe.py --out results/hexa_rail_probe.json
"""
import argparse, glob, json, math, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_learn as L  # noqa: E402
import hexa_e3a_turn_diag as D  # noqa: E402

CDIR = L.SHARE / "e3a_cache_v18c@1"
TX, TY, CAM_X = 0.75, 0.40, 0.035
VD1 = 1798045033
LAMS = (0.1, 1.0, 10.0, 100.0, 1000.0)


def ray_dist(x, y, th):
    """distance from (x, y) along heading th to the inner table boundary (|x| <= TX, |y| <= TY)."""
    c, s = np.cos(th), np.sin(th)
    with np.errstate(divide="ignore", invalid="ignore"):
        tx = np.where(c > 1e-9, (TX - x) / c, np.where(c < -1e-9, (-TX - x) / c, np.inf))
        ty = np.where(s > 1e-9, (TY - y) / s, np.where(s < -1e-9, (-TY - y) / s, np.inf))
    return np.clip(np.minimum(tx, ty), 0.0, 2.0)


def episode(st, key):
    """-> dict of per-frame arrays for frames with valid truth and straight head, or None."""
    f = CDIR / f"{key}.npz"
    if not f.exists():
        return None
    e = D.load(st)
    if "gt_valid" not in e:
        return None
    ok = D.ok_steps(e) & (np.abs(e["head_pan_deg"]) < 7.5)
    g = e["gt_robot_xy_yaw"]
    inside = (np.abs(g[:, 0]) < TX) & (np.abs(g[:, 1]) < TY)
    ok = ok & inside
    if ok.sum() < 5:
        return None
    with np.load(f) as c:
        lat, vis = c["latent"].astype(np.float32), c["vis"]
    a = e["action_id"].astype(int)
    prev_turn = np.r_[False, np.isin(a[:-1], L.TURNS)]
    cip = D.in_pusher(e)
    th = g[:, 2]
    cx, cy = g[:, 0] + CAM_X * np.cos(th), g[:, 1] + CAM_X * np.sin(th)
    return {"lat": lat[ok], "yaw": th[ok], "dist": ray_dist(cx, cy, th)[ok], "nogoal": (vis[:, 4:6].max(1) < 0.5)[ok],
            "turn": prev_turn[ok], "cip": cip[ok]}


def stack(eps):
    eps = [x for x in eps if x is not None]
    return {k: np.concatenate([x[k] for x in eps]) for k in eps[0]}, len(eps)


def targets(d):
    return np.c_[np.cos(4 * d["yaw"]), np.sin(4 * d["yaw"]), d["dist"]]


def fit(X, Y, lam):
    mu, sd = X.mean(0), X.std(0) + 1e-6
    Z = np.c_[(X - mu) / sd, np.ones(len(X))]
    R = np.eye(Z.shape[1]) * lam
    R[-1, -1] = 0.0
    W = np.linalg.solve(Z.T @ Z + R, Z.T @ Y)
    return lambda Xn: np.c_[(Xn - mu) / sd, np.ones(len(Xn))] @ W


def errors(P, d):
    a = np.degrees(np.abs((np.arctan2(P[:, 1], P[:, 0]) - 4 * d["yaw"] + np.pi) % (2 * np.pi) - np.pi)) / 4
    return a, np.abs(P[:, 2] - d["dist"]) * 100


def summary(P, d, m):
    if m.sum() < 10:
        return {"n": int(m.sum())}
    a, r = errors(P[m], {k: v[m] for k, v in d.items()})
    return {"n": int(m.sum()), "ang_med": round(float(np.median(a)), 1), "ang_p90": round(float(np.percentile(a, 90)), 1),
            "ang_gt25": round(float(np.mean(a > 25)), 3), "dist_med_cm": round(float(np.median(r)), 1),
            "dist_p90_cm": round(float(np.percentile(r, 90)), 1)}


def splits(P, d):
    ng = d["nogoal"]
    return {"all": summary(P, d, np.ones(len(ng), bool)), "nogoal": summary(P, d, ng),
            "nogoal_turn": summary(P, d, ng & d["turn"]), "nogoal_cip": summary(P, d, ng & d["cip"]),
            "nogoal_turn_cip": summary(P, d, ng & d["turn"] & d["cip"])}


def choose(tr_eps):
    """ridge lambda by an 80/20 split over episodes of the training set (angle error median)."""
    n = len(tr_eps)
    cut = max(1, int(0.8 * n))
    a, _ = stack(tr_eps[:cut]); b, _ = stack(tr_eps[cut:])
    best = None
    for lam in LAMS:
        P = fit(a["lat"], targets(a), lam)(b["lat"])
        m = float(np.median(errors(P, b)[0]))
        if best is None or m < best[1]:
            best = (lam, m)
    return best[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    live_tr, vd = [], []
    for fp in sorted(glob.glob(D.EP)):
        st = int(Path(fp).stem.split("_")[-1])
        ep = episode(str(st), str(st))
        if ep is None:
            continue
        (vd if any(lo <= st <= hi for lo, hi in D.RECENT.values()) else live_tr if st < VD1 else []).append(ep)
    s_tr, s_va, _, _, _ = L.stack_episodes(push=False, live2=True, headlook=True, live_all=True)
    sim_tr = [episode(f, Path(f).stem) for f in s_tr if "e3a_stack_sim" in f]
    sim_va = [episode(f, Path(f).stem) for f in s_va if "e3a_stack_sim" in f]
    sim_tr, sim_va = [x for x in sim_tr if x is not None], [x for x in sim_va if x is not None]
    print(json.dumps({"live_train_eps": len(live_tr), "vd_eps": len(vd), "sim_train_eps": len(sim_tr),
                      "sim_val_eps": len(sim_va)}), flush=True)
    rng = np.random.default_rng(0)
    perm = lambda xs: [xs[i] for i in rng.permutation(len(xs))]
    res = {"counts": {"live_train": len(live_tr), "vd": len(vd), "sim_train": len(sim_tr), "sim_val": len(sim_va)}}
    sets = {"vd": stack(vd)[0], "live_before_vd1": stack(live_tr)[0], "sim_val": stack(sim_va)[0]}
    for name, tr, tests in (("live", live_tr, ("vd", "sim_val")), ("sim", sim_tr, ("vd", "live_before_vd1", "sim_val"))):
        lam = choose(perm(tr))
        d, _ = stack(tr)
        f = fit(d["lat"], targets(d), lam)
        res[f"{name}_lambda"] = lam
        for t in tests:
            r = splits(f(sets[t]["lat"]), sets[t])
            res[f"{name}->{t}"] = r
            print(f"{name}->{t} (lambda {lam})", json.dumps(r), flush=True)
    # chance: constant prediction = training mean
    for t in ("vd", "sim_val"):
        dd = sets[t]
        P = np.tile(targets(stack(live_tr)[0]).mean(0), (len(dd["yaw"]), 1))
        res[f"const->{t}"] = splits(P, dd)
        print(f"const->{t}", json.dumps(res[f"const->{t}"]), flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
