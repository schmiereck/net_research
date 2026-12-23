"""Acceptance of the goal-drop retrain of E3aH1 (H9, LOGBUCH 2026-12-23) against H8all-s1. Replays the given weights
(v18c@1 cache, encoder outputs computed if missing) and reports per weights file:

  live_vd   vd1 + vd3 (held out, cross tasks): pose median / p90 cm, share of steps with yaw error > 45 deg, runs with a
            flip (>= 3 valid steps in a row with yaw error > 45 deg), turn ratio without a goal (E3a / true yaw increment,
            turn steps with no goal at t+1, E3a not flipped at t, >= 15 steps since the last goal sighting);
            vd2 separately (few cross segments)
  live_old  vh8 + vh9s + vh10 (not in any training) and live_ab va1 + vb1 + vb2 (in training: fit only): pose median /
            p90, yaw > 45 share
  sim_drop  sim validation episodes (sim_v7 seeds 113-115, headlook seed 306) with 1-2 artificial goal-free windows each
            (fixed seed, same placement rule as training): turn ratio inside the windows, yaw error at the window end,
            recovery = steps from the first goal sighting after the window until the yaw error is < 20 deg (cap 40)
  recovery  the same recovery on natural blind stretches (>= 20 frames without a goal) of all live runs above

    python scripts/hexa_e3a_drop_eval.py --weights e3a_h8all_v18c@1_s1.pt [e3a_h9_v18c@1_s0.pt ...] --out results/hexa_e3a_drop_eval.jsonl
"""
import argparse, glob, json, math, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_learn as L  # noqa: E402
import hexa_e3a_turn_diag as D  # noqa: E402
from hexa_e3a_bench import cache  # noqa: E402
from netresearch.hexa_e3a import E3aH1, wrap  # noqa: E402

ENC = "v18c@1"
CAP = 40


def manifest_stamps(series):
    m = json.load(open(L.SHARE / "e3a_stack_live" / "manifest.json"))
    return [ep["stamp"] for ep in m["episodes"] if ep["series"] in series]


def recent(series):
    out = []
    for fp in sorted(glob.glob(D.EP)):
        st = int(Path(fp).stem.split("_")[-1])
        if any(lo <= st <= hi for se, (lo, hi) in D.RECENT.items() if se in series):
            out.append(str(st))
    return out


def run(wp, st, e, mask=None):
    """E3aH1 replay; mask [T] bool removes goal sightings (vis 4/5 -> 0) at those frames. -> pose [T,3], seen [T]."""
    o = cache(ENC, st)
    f = E3aH1(wp, yaw0=L.base_yaw0(e))
    T = len(e["action_id"])
    pose, seen = np.zeros((T, 3)), np.zeros(T, bool)
    for t in range(T):
        vis = o["vis"][t].copy()
        if mask is not None and mask[t]:
            vis[4:6] = 0.0
        inp = {"pos": o["pos"][t], "vis_prob": vis, "dist_cls": o["dist"][t],
               "prev_action_id": int(e["action_id"][t - 1]) if t > 0 else 13,
               "prev_amount_cycles": float(e["amount_cycles"][t - 1]) if t > 0 else 1.0,
               "head_pan_deg": float(e["head_pan_deg"][t]), "head_tilt_deg": float(e["head_tilt_deg"][t])}
        pose[t] = f.step(inp)["pose_xy_yaw"]
        seen[t] = bool(((vis[4:6] > 0.5) & (abs(float(e["head_pan_deg"][t])) < f.pan_max)).any())
    return pose, seen


def errs(e, pose):
    g, ok = e["gt_robot_xy_yaw"], D.ok_steps(e)
    pe = np.hypot(*(pose[:, :2] - g[:, :2]).T) * 100
    ye = np.abs(np.degrees(wrap(pose[:, 2] - g[:, 2])))
    return pe, ye, ok


def flipped(ye, ok):
    n = 0
    for v, o in zip(ye, ok):
        if not o:
            continue
        n = n + 1 if v > 45 else 0
        if n >= 3:
            return True
    return False


def blind_turns(e, pose, seen, sel=None):
    """(true, E3a) turn increments in the turn direction: no goal at t+1, E3a not flipped at t, >= 15 steps since the
    last goal sighting (sel None) or t inside sel."""
    a, g, ok = e["action_id"].astype(int), e["gt_robot_xy_yaw"], D.ok_steps(e)
    sg = D.since_goal(seen)
    out = []
    for t in range(len(a) - 1):
        s = D.turn_sign(int(a[t]))
        if not (s and ok[t] and ok[t + 1] and float(e["amount_cycles"][t]) == 1.0 and not seen[t + 1]):
            continue
        if abs(math.degrees(wrap(pose[t, 2] - g[t, 2]))) >= 45:
            continue
        if (sel is None and sg[t] >= 15) or (sel is not None and sel[t]):
            out.append((s * math.degrees(wrap(g[t + 1, 2] - g[t, 2])), s * math.degrees(wrap(pose[t + 1, 2] - pose[t, 2]))))
    return out


def recoveries(ye, ok, seen, windows):
    """windows: list of (t0, t1) goal-free frame ranges. -> list of (yaw err at t1-1, steps to < 20 deg or None)."""
    out = []
    T = len(ye)
    for t0, t1 in windows:
        ts = next((t for t in range(t1, T) if seen[t]), None)
        if ts is None or not ok[t1 - 1]:
            continue
        rec = next((t - ts for t in range(ts, min(ts + CAP, T)) if ok[t] and ye[t] < 20), None)
        out.append((float(ye[t1 - 1]), rec))
    return out


def natural_windows(seen, n_min=20):
    out, t0 = [], None
    for t, v in enumerate(list(seen) + [True]):
        if not v and t0 is None:
            t0 = t
        elif v and t0 is not None:
            if t - t0 >= n_min and t < len(seen):
                out.append((t0, t))
            t0 = None
    return out


def ratio(rows):
    if not rows:
        return None
    tr, es = np.array([r[0] for r in rows]), np.array([r[1] for r in rows])
    return {"n": len(rows), "ratio": round(float(es.sum() / max(tr.sum(), 1e-6)), 3),
            "under_half": round(float(np.mean(es < 0.5 * tr)), 3)}


def rec_summary(rr):
    if not rr:
        return None
    st = np.array([r[1] if r[1] is not None else CAP for r in rr], float)
    return {"n": len(rr), "yaw_err_end_med": round(float(np.median([r[0] for r in rr])), 1),
            "steps_med": round(float(np.median(st)), 1), "steps_mean": round(float(st.mean()), 2),
            "within5": round(float(np.mean(st <= 5)), 3), "not_within_cap": round(float(np.mean(st >= CAP)), 3)}


def pose_summary(P, Y):
    P, Y = np.concatenate(P), np.concatenate(Y)
    return {"n": len(P), "pose_med": round(float(np.median(P)), 1), "pose_p90": round(float(np.percentile(P, 90)), 1),
            "yaw45": round(float(np.mean(Y > 45)), 3)}


def live_set(wp, sts):
    P, Y, nflip, turns, rec, n = [], [], 0, [], [], 0
    for st in sts:
        e = D.load(st)
        if "gt_valid" not in e or not D.ok_steps(e).any():
            continue
        pose, seen = run(wp, st, e)
        pe, ye, ok = errs(e, pose)
        P.append(pe[ok]); Y.append(ye[ok])
        nflip += flipped(ye, ok); n += 1
        turns += blind_turns(e, pose, seen)
        rec += recoveries(ye, ok, seen, natural_windows(seen))
    return {"runs": n, "flip_runs": nflip, **pose_summary(P, Y), "blind_turn": ratio(turns)}, rec


def sim_set(wp, files):
    turns, rec, masked, n_turn_w = [], [], 0, [0, 0]
    for i, f in enumerate(files):
        e = D.load(f)
        rng = np.random.default_rng(777 + i)
        m = L.drop_windows(e["action_id"], rng, p_turn=0.8, n_len=(20, 60))
        acts = e["action_id"].astype(int)
        n_turn_w[0] += int((m & np.isin(acts, L.TURNS)).sum()); n_turn_w[1] += int(m.sum())
        pose, seen = run(wp, f, e, mask=m)
        pe, ye, ok = errs(e, pose)
        turns += blind_turns(e, pose, seen, sel=m)
        win, t0 = [], None
        for t, v in enumerate(list(m) + [False]):
            if v and t0 is None:
                t0 = t
            elif not v and t0 is not None:
                if t < len(m):
                    win.append((t0, t))
                t0 = None
        rec += recoveries(ye, ok, seen, win)
        masked += int(m.sum())
    return {"episodes": len(files), "masked_frames": masked, "turn_share_in_windows": round(n_turn_w[0] / max(n_turn_w[1], 1), 3),
            "blind_turn_in_windows": ratio(turns), "recovery": rec_summary(rec)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", nargs="+", required=True)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    _, s_va, _, _, _ = L.stack_episodes(push=False, live2=True, headlook=True, live_all=True)
    sim_val = [f for f in s_va if "e3a_stack_sim" in f]
    sets = {"vd1_vd3": recent(("vd1", "vd3")), "vd2": recent(("vd2",)),
            "vh8_vh9s_vh10": manifest_stamps(("vh8", "vh9s", "vh10")), "live_ab_fit": manifest_stamps(L.LIVE_AB)}
    print(json.dumps({k: len(v) for k, v in sets.items()} | {"sim_val": len(sim_val)}), flush=True)
    for w in a.weights:
        wp = str(L.SHARE / w)
        row, rec_all = {"weights": w}, []
        for k, sts in sets.items():
            row[k], rec = live_set(wp, sts)
            rec_all += rec
            print(w, k, json.dumps(row[k]), flush=True)
        row["recovery_live_natural"] = rec_summary(rec_all)
        row["sim_drop"] = sim_set(wp, sim_val)
        print(w, "recovery_live_natural", json.dumps(row["recovery_live_natural"]), flush=True)
        print(w, "sim_drop", json.dumps(row["sim_drop"]), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
