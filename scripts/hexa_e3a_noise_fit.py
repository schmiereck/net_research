"""E3a noise model for the state-only RL env (HexaPush sim/rl_push_env.py, E3aNoiseParams.from_json), fitted on live
runs against the overhead truth.

Pose: the robot's own E3a pose as the planner used it (stack_pose_xy_yaw), error e_t = estimate - truth.
  AR(1) per axis: e_t = rho e_{t-1} + u_t; u_t robust Gaussian (sd = 1.4826 MAD) plus rare jumps (|u| > JUMP_K sd).
  push_arc_scale: arc steps with a can in the pusher, estimated displacement projected on the true one / true length.
Cans: offline replay of the E3a weights on the same episodes (E3aH1 gives the can map and its age).
  in_view_sd: per-axis error of cans seen this step; can_miss_p / can_fp_p against the geometric field of view;
  can_age_drift: growth of the remembered-can error per step of age.
cip: learned can-in-pusher flag of the target can vs gt_can_in_pusher.

    python scripts/hexa_e3a_noise_fit.py --out results/e3a_noise_v1.json
"""
import argparse, json, math, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_learn as L  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402
from netresearch.hexa_e3a import E3aH1  # noqa: E402
from hexa_e3a_meas import episode_errors  # noqa: E402

JUMP_K = 5.0
RHO_MAX = 0.995
ARC = (5, 6)
SETS = {"nominal": (("vh8", "vh9s"), "e3a_h8all_v18c@1_s1.pt"),   # driven with H8all-s1, not in its training
        "stress": (("vh6", "vh7"), "e3a_h7all_v18c@1_s0.pt")}     # older models: yaw flips, under-integration


def wrapd(a):
    return (a + 180.0) % 360.0 - 180.0


def ar1(E, pairs):
    """E [N, d] errors, pairs list of (i_prev, i): pooled rho, robust innovation sd, jump rate and jump sd."""
    a = np.array([E[i] for i, _ in pairs]); b = np.array([E[j] for _, j in pairs])
    rho = float((a * b).sum() / max((a * a).sum(), 1e-12))
    u = b - rho * a
    sd = float(1.4826 * np.median(np.abs(u - np.median(u, 0))))
    big = np.abs(u).max(1) > JUMP_K * sd
    jsd = float(np.sqrt((u[big] ** 2).mean())) if big.any() else 0.0
    return {"rho": round(rho, 4), "step_sd": sd, "jump_p": round(float(big.mean()), 4), "jump_sd": jsd,
            "n_pairs": len(pairs)}


def fit(series, weights, enc="v18c@1"):
    ser = L.live_series()
    files = [str(next((L.SHARE / "e3a_stack_live").glob(f"live_fsm_*_{s}.npz"))) for s, v in sorted(ser.items())
             if v in series]
    EXY, EYAW, pairs, scales_push, scales_free, errn, erry = [], [], [], [], [], [], []
    cip = {"tp": 0, "fn": 0, "fp": 0, "tn": 0, "switch": 0, "n": 0}
    cipk = {c: [0, 0] for c in range(4)}          # per target can: [missed, in pusher]
    can_seen, can_inview, can_age = [], [], []
    for f in files:
        d = np.load(f)
        g, est = d["gt_robot_xy_yaw"].astype(float), d["stack_pose_xy_yaw"].astype(float)
        ok = d["gt_valid"] & (np.abs(d["gt_dt_ms"]) <= 60) & d["stack_pose_valid"]
        act = d["action_id"].astype(int)
        T = len(act)
        base = len(EXY)
        for t in range(T):
            EXY.append(est[t, :2] - g[t, :2]); EYAW.append([wrapd(math.degrees(est[t, 2] - g[t, 2]))])
            if ok[t]:
                errn.append(float(np.hypot(*(est[t, :2] - g[t, :2])))); erry.append(abs(EYAW[-1][0]))
        for t in range(1, T):
            if ok[t] and ok[t - 1]:
                pairs.append((base + t - 1, base + t))
        inp = d["gt_can_in_pusher"]
        for t in range(T - 1):
            if ok[t] and ok[t + 1] and act[t] in ARC:
                gd = g[t + 1, :2] - g[t, :2]; ed = est[t + 1, :2] - est[t, :2]
                n2 = float(gd @ gd)
                if n2 > 0.01 ** 2:
                    (scales_push if inp[t].any() else scales_free).append(float(ed @ gd) / n2)
        k = int(d["safety_target_can"])
        if bool(d["capture_learned"]) and 0 <= k < 4:
            pred = d["learned_cip_p"][:, k] > float(d["learned_cip_thr"])
            for t in range(T):
                if d["gt_valid"][t]:
                    gt_ = bool(inp[t, k])
                    cip["tp" if gt_ and pred[t] else "fn" if gt_ else "fp" if pred[t] else "tn"] += 1
                    cip["n"] += 1
                    if gt_:
                        cipk[k][1] += 1; cipk[k][0] += int(not pred[t])
                    if t and pred[t] != pred[t - 1]:
                        cip["switch"] += 1
        # can map: offline replay of the E3a weights on this episode
        _, _, _, rec = L.run_class(lambda y: E3aH1(str(L.SHARE / weights), yaw0=y, yaw_var_scale=1.5), f, enc, False)
        pan = hp.pan_actual(d["head_pan_deg"]); tilt = d["head_tilt_deg"]
        for t, (x, P, valid, m, S, age) in enumerate(rec):
            if not ok[t]:
                continue
            for c in range(4):
                if not d["gt_cans_valid"][t, c]:
                    continue
                rel = hp.to_robot(d["gt_cans_xy"][t, c].astype(float), g[t])
                vis = hp.in_view(rel, float(pan[t]), float(tilt[t]), 0.0, 0.11) and np.hypot(*rel) < 1.2
                seen = int(age[c]) == 0 and np.isfinite(m[c]).all()
                can_inview.append((vis, seen))
                if np.isfinite(m[c]).all():
                    e = m[c] - d["gt_cans_xy"][t, c]
                    if seen:
                        can_seen.append(e)
                    elif age[c] > 0:
                        can_age.append((int(age[c]), float(np.hypot(*e))))
    EXY, EYAW = np.array(EXY), np.array(EYAW)
    px, py_ = ar1(EXY, pairs), ar1(EYAW, pairs)
    emp = float(np.sqrt(np.mean(EXY[[j for _, j in pairs]] ** 2)))
    if px["rho"] > RHO_MAX:                       # random-walk-like: cap rho, keep the empirical spread
        px["rho"] = RHO_MAX
        px["step_sd"] = emp * math.sqrt(1 - RHO_MAX ** 2)
    cs = np.array(can_seen); vi = np.array(can_inview, bool); ca = np.array(can_age)
    rs = lambda a: float(1.4826 * np.median(np.abs(a - np.median(a))))
    # remembered-can error growth: slope of the median error over age bins 1..60
    bins = [(1, 5), (5, 10), (10, 20), (20, 40), (40, 80)]
    med = [(np.mean(b), float(np.median(ca[(ca[:, 0] >= b[0]) & (ca[:, 0] < b[1]), 1])))
           for b in bins if ((ca[:, 0] >= b[0]) & (ca[:, 0] < b[1])).sum() >= 20]
    slope = float(np.polyfit([m_[0] for m_ in med], [m_[1] for m_ in med], 1)[0]) if len(med) >= 2 else 0.0
    sp, sf = np.array(scales_push), np.array(scales_free)
    # raw per-sighting measurement noise of the encoder (vis > 0.5, |pan| < 7.5), body frame, before E3a filtering
    M = np.array([x for f in files for x in episode_errors(f, enc)])
    rr, bb = M[:, 2], M[:, 3]
    core = np.abs(bb) <= 15.0
    meas = {"can_meas_range_bias_m": round(float(np.median(rr)), 4), "can_meas_range_sd_m": round(rs(rr), 4),
            "can_meas_bearing_sd_deg": round(rs(bb[core]), 2), "can_meas_bearing_outlier_p": round(float((~core).mean()), 4),
            "can_meas_bearing_outlier_sd_deg": round(float(np.sqrt(np.mean(bb[~core] ** 2))), 1) if (~core).any() else 0.0}
    r_med = float(np.median(M[:, 1]))
    meas["can_meas_iso_sd_m"] = round(math.sqrt((meas["can_meas_range_sd_m"] ** 2
                                                + (r_med * math.radians(meas["can_meas_bearing_sd_deg"])) ** 2) / 2), 4)
    out = {
        "pose_ar_rho": px["rho"], "pose_step_sd_m": round(px["step_sd"], 4),
        "yaw_ar_rho": py_["rho"], "yaw_step_sd_deg": round(py_["step_sd"], 3),
        "jump_p_per_step": round((px["jump_p"] + py_["jump_p"]) / 2, 4),
        "jump_pos_p_per_step": px["jump_p"], "jump_pos_sd_m": round(px["jump_sd"], 4),
        "jump_yaw_p_per_step": py_["jump_p"], "jump_yaw_sd_deg": round(py_["jump_sd"], 2),
        "push_arc_scale_mean": round(float(np.median(sp)), 3) if len(sp) else None,
        "push_arc_scale_sd": round(rs(sp), 3) if len(sp) else None,
        "free_arc_scale_mean": round(float(np.median(sf)), 3) if len(sf) else None,
        "free_arc_scale_sd": round(rs(sf), 3) if len(sf) else None,
        # per-sighting noise for the env (v2); the map error of seen cans is a check target, not sighting noise
        "can_in_view_sd_m": None,
        **meas,
        "can_miss_p": round(float((~vi[vi[:, 0], 1]).mean()), 4),
        "can_fp_p": round(float(vi[~vi[:, 0], 1].mean()), 4),
        "can_age_drift_m_per_step": round(slope, 5),
        "cip_drop_p": round(cip["fn"] / max(cip["tp"] + cip["fn"], 1), 4),
        "cip_false_p": round(cip["fp"] / max(cip["fp"] + cip["tn"], 1), 4),
        "cip_drop_p_by_can": {"RGBY"[c]: round(v[0] / v[1], 3) if v[1] else None for c, v in cipk.items()},
        "check": {
            "pose_err_cm_median": round(float(np.median(errn)) * 100, 1),
            "pose_err_cm_p90": round(float(np.percentile(errn, 90)) * 100, 1),
            "yaw_err_deg_median": round(float(np.median(erry)), 1), "yaw_err_deg_p90": round(float(np.percentile(erry, 90)), 1),
            "ar_stationary_sd_m": round(px["step_sd"] / math.sqrt(max(1 - px["rho"] ** 2, 1e-6)), 4),
            "empirical_axis_sd_m": round(emp, 4),
            "can_map_err_axis_sd_m_seen": round(float(np.mean([rs(cs[:, 0]), rs(cs[:, 1])])), 4),
            "can_meas_range_median_m": round(r_med, 3), "n_meas": len(M),
            "n_pose_pairs": px["n_pairs"], "n_push_arc": len(sp), "n_free_arc": len(sf),
            "n_can_seen": len(cs), "n_can_in_view_gt": int(vi[:, 0].sum()), "cip_n": cip["n"],
            "cip_switch_p_per_step": round(cip["switch"] / max(cip["n"], 1), 4),
            "remembered_err_by_age": [[round(a, 1), round(e, 3)] for a, e in med]},
        "source": {"series": list(series), "episodes": len(files), "pose": "stack_pose_xy_yaw (live E3a as used)",
                   "cans": f"offline replay {weights} on {enc}", "jump_rule": f"|innovation| > {JUMP_K} robust sd"},
    }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/e3a_noise_v2.json")
    a = ap.parse_args()
    res = {"schema": "E3aNoiseParams v2", "units": "m, deg, per planner step",
           "v2": "can_in_view_sd_m of v1 was the world error of seen cans in the E3a map (it already contains the pose "
                 "error); used as per-sighting noise it double-counts. v2: per-sighting body-frame noise can_meas_* "
                 "(raw encoder vs overhead truth) and can_in_view_sd_m = can_meas_iso_sd_m (isotropic equivalent at the "
                 "median sighting range); the v1 value moved to check.can_map_err_axis_sd_m_seen.",
           "note": "nominal = current deployment (v18c@1 + H8all-s1); stress = older weights with yaw flips and "
                   "push under-integration, for domain randomisation"}
    for name, (series, w) in SETS.items():
        res[name] = fit(series, w)
        res[name]["can_in_view_sd_m"] = res[name]["can_meas_iso_sd_m"]
        print(name, json.dumps(res[name]), flush=True)
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
