"""E3a mid-run re-anchoring on stored live runs (diagnosis for the planner, HighLevel 2026-12-23; no training, no change
to netresearch/hexa_e3a.py).

Episodes: HexaPush live_fsm live runs with overhead truth, stamp >= 1797840622 (all driven with E3aH1 H8all-s1, none in
its training). Per episode the live E3a (H8all-s1 on v18c@1) is replayed from the start. Then, at restart steps t0
(every --every steps), fresh estimators run for --horizon steps on the same encoder outputs and logged actions:

  h1_cont      the replayed H8all-s1 simply continuing (what the robot had)
  oracle_b1    E3aB1 started at the TRUE pose (P0 10 cm / 15 deg): question 1 for the explicit filter
  oracle_h1    E3aH1 H8all-s1 with fresh GRU state, inner E3aB1 and yaw0 set to the TRUE pose: question 1 for H1
  self_origin  E3aB1(start="unanchored") as it exists (12 yaws at the table centre): question 2, today's option
  self_grid    as self_origin but hypotheses on a position grid over the table (5 x 3) x 12 yaws: question 2, no help
               from outside; pose_valid only after the first accepted goal fix

E3aB1 variants use pan_max 65 (v18c@1 gives robot-frame bearings under head pan, like the H1 weights).
Question 3: per step of the full H1 replay, own sd (yaw, xy) against the true error (AUC, thresholds).

  python scripts/hexa_e3a_reanchor.py --out results/hexa_e3a_reanchor.jsonl
"""
import argparse, glob, json, math, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_learn as L  # noqa: E402
from hexa_e3a_bench import cache  # noqa: E402
from netresearch.hexa_e3a import E3aB1, E3aBridge, E3aH1, _EKF, GOALS, MOTION_B1, NOISE_B1, wrap  # noqa: E402

EP = r"C:/Users/thomas/Projekte/HexaPush/data/episodes/live_fsm/live_fsm_live_*.npz"
ENC = "v18c@1"
PAN = 65.0


def inputs(e, o, t):
    return {"pos": o["pos"][t], "vis_prob": o["vis"][t], "dist_cls": o["dist"][t],
            "prev_action_id": int(e["action_id"][t - 1]) if t > 0 else 13,
            "prev_amount_cycles": float(e["amount_cycles"][t - 1]) if t > 0 and "amount_cycles" in e.files else 1.0,
            "head_pan_deg": float(e["head_pan_deg"][t]), "head_tilt_deg": float(e["head_tilt_deg"][t])}


def b1_at(pose):
    f = E3aB1(start="home", yaw0=float(pose[2]), pan_max=PAN)
    f.h[0].x = np.array(pose, float)
    return f


def h1_at(wp, pose):
    f = E3aH1(wp, yaw0=float(pose[2]))
    f.b1.h[0].x = np.array(pose, float)
    f.map.x = np.array(pose, float)
    return f


def grid(yaw_ref):
    f = E3aB1(start="unanchored", yaw0=yaw_ref, pan_max=PAN)
    P0 = np.diag([0.17 ** 2, 0.17 ** 2, math.radians(15) ** 2])
    f.h = [_EKF((x, y, wrap(yaw_ref + i * math.pi / 6)), P0, MOTION_B1, NOISE_B1)
           for x in (-0.6, -0.3, 0.0, 0.3, 0.6) for y in (-0.25, 0.0, 0.25) for i in range(12)]
    return f


def auc(score, pos):
    score, pos = np.asarray(score, float), np.asarray(pos, bool)
    if pos.all() or not pos.any():
        return None
    r = np.argsort(np.argsort(score)) + 1.0
    n1, n0 = pos.sum(), (~pos).sum()
    return round(float((r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)), 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", default="e3a_h8all_v18c@1_s1.pt")
    ap.add_argument("--every", type=int, default=30)
    ap.add_argument("--horizon", type=int, default=60)
    ap.add_argument("--min-stamp", type=int, default=1797840622)
    ap.add_argument("--out", default=None)
    ap.add_argument("--bridge", default="", help="comma list switch:blend -> E3aBridge variants at the true pose (and "
                    "one noisy pose 5 cm / 10 deg for the first) instead of the self_* variants")
    a = ap.parse_args()
    wp = str(L.SHARE / a.weights)
    files = sorted(f for f in glob.glob(EP) if int(Path(f).stem.split("_")[-1]) >= a.min_stamp)
    U, R, per_ep = [], [], []
    rng = np.random.default_rng(0)
    for fp in files:
        st = Path(fp).stem.split("_")[-1]
        e = np.load(fp)
        if "gt_robot_xy_yaw" not in e.files:
            continue
        o = cache(ENC, st)
        g = e["gt_robot_xy_yaw"]
        ok = e["gt_valid"] & (np.abs(e["gt_dt_ms"]) <= 60.0)
        T = len(e["action_id"])
        y0 = L.base_yaw0(e)
        f = E3aH1(wp, yaw0=y0)
        X, P = [], []
        for t in range(T):
            s = f.step(inputs(e, o, t))
            X.append(s["pose_xy_yaw"].astype(float)); P.append(s["cov_pose"].astype(float))
        X, P = np.array(X), np.array(P)
        pe = np.hypot(*(X[:, :2] - g[:, :2]).T)
        ye = np.abs(np.degrees(wrap(X[:, 2] - g[:, 2])))
        live = e["stack_pose_xy_yaw"]
        rep = np.hypot(*(X[:, :2] - live[:, :2]).T)
        for t in np.where(ok)[0]:
            # goal-sighting check: bearing of a seen goal predicted from the E3a pose vs measured (encoder)
            inn = np.nan
            for k in (0, 1):
                r_ = float(o["dist"][t, 4 + k]); b_ = math.atan2(o["pos"][t, 4 + k, 1], o["pos"][t, 4 + k, 0])
                if o["vis"][t, 4 + k] > 0.5 and 0.15 < r_ < 1.8 and abs(float(e["head_pan_deg"][t])) < PAN:
                    d = GOALS[k] - X[t, :2]
                    bh = math.atan2(d[1], d[0]) - X[t, 2]
                    inn = np.nanmax([inn, abs(math.degrees(wrap(b_ - bh)))])
            U.append((pe[t], ye[t], math.sqrt(P[t, 2, 2]), math.sqrt(P[t, 0, 0] + P[t, 1, 1]), st, inn))
        per_ep.append({"stamp": st, "T": T, "replay_vs_live_cm_median": round(float(np.median(rep)) * 100, 1),
                       "pose_err_cm_median": round(float(np.median(pe[ok])) * 100, 1),
                       "yaw_err_deg_max": round(float(ye[ok].max()), 0),
                       "steps_yaw_gt45": int((ye[ok] > 45).sum())})
        print(json.dumps(per_ep[-1]), flush=True)
        for t0 in range(a.every, T - 10, a.every):
            if not ok[t0]:
                continue
            if a.bridge:
                ests = {"oracle_b1": b1_at(g[t0]), "oracle_h1": h1_at(wp, g[t0])}
                for i, sb in enumerate(a.bridge.split(",")):
                    sw, bl = (int(v) for v in sb.split(":"))
                    ests[f"bridge_{sw}_{bl}"] = E3aBridge(wp, g[t0], switch=sw, blend=bl)
                    if i == 0:
                        n = rng.standard_normal(3)
                        gn = g[t0] + np.r_[0.05 * n[0], 0.05 * n[1], math.radians(10) * n[2]]
                        ests[f"bridge_{sw}_{bl}_noisy"] = E3aBridge(wp, gn, switch=sw, blend=bl)
            else:
                ests = {"oracle_b1": b1_at(g[t0]), "oracle_h1": h1_at(wp, g[t0]),
                        "self_origin": E3aB1(start="unanchored", yaw0=y0, pan_max=PAN), "self_grid": grid(y0)}
            for t in range(t0, min(T, t0 + a.horizon)):
                inp = inputs(e, o, t)
                if t == t0:
                    inp["prev_action_id"] = 13          # fresh start: no motion before the first frame
                k = t - t0
                for name, est in ests.items():
                    s = est.step(inp)
                    if ok[t]:
                        x = s["pose_xy_yaw"].astype(float)
                        R.append((name, st, t0, k, bool(s["pose_valid"]), float(np.hypot(*(x[:2] - g[t, :2]))),
                                  abs(math.degrees(wrap(x[2] - g[t, 2]))), bool(ye[t0] > 45)))
                if ok[t]:
                    R.append(("h1_cont", st, t0, k, True, float(pe[t]), float(ye[t]), bool(ye[t0] > 45)))
    # ---- question 3: own uncertainty vs error
    pe_, ye_, sy, sx = (np.array([u[i] for u in U]) for i in range(4))
    flip, far = ye_ > 45, pe_ > 0.30
    q3 = {"n_steps": len(U), "n_eps": len(per_ep), "share_yaw_gt45": round(float(flip.mean()), 3),
          "share_pos_gt30": round(float(far.mean()), 3),
          "auc_sdyaw_for_yaw45": auc(sy, flip), "auc_sdxy_for_pos30": auc(sx, far),
          "auc_sdyaw_for_pos30": auc(sy, far),
          "sdyaw_rad_median_ok": round(float(np.median(sy[~flip])), 3),
          "sdyaw_rad_median_flip": round(float(np.median(sy[flip])), 3) if flip.any() else None,
          "sdxy_m_median_ok": round(float(np.median(sx[~far])), 3),
          "sdxy_m_median_far": round(float(np.median(sx[far])), 3) if far.any() else None, "thr": []}
    inn = np.array([u[5] for u in U])
    has = np.isfinite(inn)
    q3["goal_check"] = {"share_steps_with_goal": round(float(has.mean()), 3),
                        "auc_for_yaw45": auc(inn[has], flip[has]), "thr": []}
    for thr in (20, 30, 45):
        fl = inn[has] > thr
        q3["goal_check"]["thr"].append({"bearing_deg": thr, "recall_yaw45": round(float(fl[flip[has]].mean()), 3),
                                        "flag_share_ok": round(float(fl[~flip[has]].mean()), 3)})
    for thr in (0.2, 0.3, 0.5, 0.8, 1.2):
        fl = sy > thr
        q3["thr"].append({"sdyaw_rad": thr, "recall_yaw45": round(float(fl[flip].mean()), 3) if flip.any() else None,
                          "flag_share_ok": round(float(fl[~flip].mean()), 3),
                          "precision": round(float(flip[fl].mean()), 3) if fl.any() else None})
    print(json.dumps({"q3": q3}), flush=True)
    # ---- questions 1 / 2: restart quality
    q12 = {}
    names = ["h1_cont"] + [n for n in dict.fromkeys(r[0] for r in R) if n != "h1_cont"]
    for name, part in [(n, p) for p in ("all", "h1_flipped_at_t0") for n in names]:
        rows = [r for r in R if r[0] == name and (part == "all" or r[7])]
        d = {}
        for lo, hi in ((0, 5), (5, 10), (10, 20), (20, 30), (30, 45), (45, 60)):
            sel = [r for r in rows if lo <= r[3] < hi]
            v = [r for r in sel if r[4]]
            if not sel:
                continue
            pe2 = np.array([r[5] for r in v]) * 100
            ye2 = np.array([r[6] for r in v])
            d[f"k{lo}_{hi}"] = {"valid": round(len(v) / len(sel), 3), "n": len(sel),
                                "pos_cm_med": round(float(np.median(pe2)), 1) if len(v) else None,
                                "pos_cm_p90": round(float(np.percentile(pe2, 90)), 1) if len(v) else None,
                                "yaw_deg_med": round(float(np.median(ye2)), 1) if len(v) else None,
                                "yaw_gt45": round(float((ye2 > 45).mean()), 3) if len(v) else None}
        starts = sorted({(r[1], r[2]) for r in rows})
        if name.startswith("self"):
            lock = []
            for st, t0 in starts:
                ks = [r[3] for r in rows if r[1] == st and r[2] == t0 and r[4]]
                lock.append(min(ks) if ks else None)
            got = [k for k in lock if k is not None]
            d["locked_share"] = round(len(got) / len(lock), 3)
            d["lock_step_median"] = float(np.median(got)) if got else None
        d["n_restarts"] = len(starts)
        q12[f"{name}/{part}"] = d
        print(name, part, json.dumps(d), flush=True)
    for name in names:                                                    # the vc1 L2 case
        for t0 in sorted({r[2] for r in R if r[1] == "1798037678"}):
            v = [r for r in R if r[0] == name and r[1] == "1798037678" and r[2] == t0 and r[3] >= 10 and r[4]]
            if v:
                print("vc1L2", name, t0, "pos_cm_med", round(float(np.median([r[5] for r in v])) * 100, 1),
                      "yaw_med", round(float(np.median([r[6] for r in v])), 0))
    if a.out:
        with open(a.out, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"weights": a.weights, "enc": ENC, "every": a.every, "horizon": a.horizon, "bridge": a.bridge,
                                 "episodes": per_ep, "q3": q3, "restart": q12}) + "\n")


if __name__ == "__main__":
    main()
