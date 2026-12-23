"""Diagnosis (HighLevel 2026-12-23, no training): why the E3a pose (H8all-s1) loses its yaw on cross tasks.

(1) Turn segments in the H8all training set (same episodes and weights per copy as `hexa_e3a_learn.py --stack --live2
    --headlook --live-all --oversample 6`): share of turn steps with a can in the pusher, segments of >= 6 / >= 10
    turns in a row (~90 / ~160 deg) with a can, by source; the same on the recent live runs for comparison.
(2) True ego-motion per action by source (yaw per FWD / BACK step, per turn step: first step of a segment vs later,
    can in the pusher or not), against MOTION_B1 (the table E3aB1 integrates inside E3aH1) and MOTION_TRAIN.
(3) H8all-s1 replay (v18c@1 cache, computed if missing): E3a yaw increment against the true one per turn step, by
    source, can in the pusher or not, goal seen at the next frame or not. Live training runs are in-sample.
(4) Same replay, turn steps without a goal at t+1 and with E3a not yet flipped (< 45 deg): the learned E3a increment
    against the increment of its own inner E3aB1 (fixed step table), with and without a 'riding' can (seen close at
    the same bearing before and after the step), and by steps since the last goal sighting.
(5) --fwd-recent: yaw per FWD / BACK step on the recent live runs (truth, E3a, inner E3aB1), added to --out.

Can in the pusher: geometric from the truth for every source (0 < bx - FRONT < 0.13 m, |by| < 0.09 m, as HexaPush
target_memory); for live runs the agreement with gt_can_in_pusher is printed.

    python scripts/hexa_e3a_turn_diag.py [--no-replay] [--out results/hexa_e3a_turn_diag.json]
    python scripts/hexa_e3a_turn_diag.py --fwd-recent --out results/hexa_e3a_turn_diag.json
"""
import argparse, glob, json, math, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_learn as L  # noqa: E402
from hexa_e3a_bench import cache, epfile  # noqa: E402
from netresearch.hexa_e3a import MOTION_B1, E3aH1, wrap  # noqa: E402

EP = "C:/Users/thomas/Projekte/HexaPush/data/episodes/live_fsm/live_fsm_live_*.npz"
FRONT, DEPTH, HALF_W = 0.085, 0.13, 0.09
TURN_L, TURN_R = (3, 7), (4, 8)
MOTION_TRAIN = {1: -1.7, 2: 1.7, 3: 16.15, 4: -16.1}
RECENT = {"vd1": (1798045033, 1798045839), "vd2": (1798047179, 1798047825), "vd3": (1798048654, 1798052978)}
KEYS = ("action_id", "amount_cycles", "head_pan_deg", "head_tilt_deg", "task_id", "gt_robot_xy_yaw", "gt_valid",
        "gt_dt_ms", "gt_cans_xy", "gt_cans_valid")


class _E(dict):
    @property
    def files(self):
        return list(self.keys())


def source_of(st):
    s = str(st)
    if "e3a_stack_sim_v7_headlook" in s:
        return "sim_headlook"
    if "e3a_stack_sim_v7" in s:
        return "sim_v7"
    if s.endswith(".npz"):
        return "live_postcal" if L.post_cal(s) else "live_precal"
    return "live_old"


def load(st):
    z = np.load(epfile(st))
    e = _E({k: z[k] for k in KEYS if k in z.files})
    e["gt_can_in_pusher"] = z["gt_can_in_pusher"] if "gt_can_in_pusher" in z.files else None
    return e


def in_pusher(e):
    """[T] any of cans 0-3 in the pusher by the truth (geometric)."""
    g, c, cv = e["gt_robot_xy_yaw"], e["gt_cans_xy"], e["gt_cans_valid"]
    d = c[:, :4] - g[:, None, :2]
    co, si = np.cos(g[:, 2])[:, None], np.sin(g[:, 2])[:, None]
    bx, by = co * d[..., 0] + si * d[..., 1], -si * d[..., 0] + co * d[..., 1]
    return ((bx - FRONT > 0) & (bx - FRONT < DEPTH) & (np.abs(by) < HALF_W) & cv[:, :4]).any(1)


def ok_steps(e):
    return e["gt_valid"] & (np.abs(e["gt_dt_ms"]) <= 60.0)


def turn_sign(a):
    return 1 if a in TURN_L else -1 if a in TURN_R else 0


def segments(a):
    """maximal runs of consecutive same-direction turns: list of (t0, length, sign)."""
    out, t = [], 0
    while t < len(a):
        s = turn_sign(int(a[t]))
        if s == 0:
            t += 1
            continue
        t1 = t
        while t1 < len(a) and turn_sign(int(a[t1])) == s:
            t1 += 1
        out.append((t, t1 - t, s))
        t = t1
    return out


def steps(e):
    """per-step rows: (t, action, cycles, true dyaw deg, can in pusher at t, step index in turn segment or -1)."""
    a, g, ok = e["action_id"].astype(int), e["gt_robot_xy_yaw"], ok_steps(e)
    cyc = e["amount_cycles"] if "amount_cycles" in e else np.ones(len(a))
    cip = in_pusher(e)
    pos = np.full(len(a), -1)
    for t0, n, _ in segments(a):
        pos[t0:t0 + n] = np.arange(n)
    rows = []
    for t in range(len(a) - 1):
        if ok[t] and ok[t + 1] and float(cyc[t]) == 1.0:
            rows.append((t, int(a[t]), math.degrees(wrap(g[t + 1, 2] - g[t, 2])), bool(cip[t]), int(pos[t])))
    return rows, cip


def med(x):
    return round(float(np.median(x)), 2) if len(x) else None


def motion_table(rows):
    """rows: (weight, action, dyaw, cip, segpos) -> dict."""
    R = {}
    def put(k, w, v):
        R.setdefault(k, ([], []))
        R[k][0].append(v); R[k][1].append(w)
    for w, a, dy, cip, sp in rows:
        tag = "cip" if cip else "free"
        if a in (1, 2):
            put(f"{'FWD' if a == 1 else 'BACK'}_{tag}", w, dy)
        s = turn_sign(a)
        if s:
            put(f"turn_{'first' if sp == 0 else 'later'}_{tag}", w, s * dy)
    out = {}
    for k, (v, w) in sorted(R.items()):
        v, w = np.array(v), np.array(w, float)
        o = np.argsort(v); c = np.cumsum(w[o]) / w.sum()
        out[k] = {"n": len(v), "median_deg": round(float(v[o][np.searchsorted(c, 0.5)]), 2)}
    return out


def seg_table(eps):
    """eps: list of (weight, e, cip) -> turn statistics."""
    n_steps = n_turn = n_turn_cip = 0.0
    seg = {"ge6": 0.0, "ge6_cip": 0.0, "ge10": 0.0, "ge10_cip": 0.0}
    for w, e, cip in eps:
        a = e["action_id"].astype(int)
        n_steps += w * len(a)
        for t0, n, _ in segments(a):
            n_turn += w * n
            n_turn_cip += w * float(cip[t0:t0 + n].sum())
            c = bool(cip[t0])
            for m in (6, 10):
                if n >= m:
                    seg[f"ge{m}"] += w
                    seg[f"ge{m}_cip"] += w * c
    return {"steps_w": n_steps, "turn_share": round(n_turn / max(n_steps, 1), 4),
            "turn_cip_share_of_steps": round(n_turn_cip / max(n_steps, 1), 4),
            "turn_cip_share_of_turns": round(n_turn_cip / max(n_turn, 1), 4),
            **{k: round(v, 1) for k, v in seg.items()}}


def replay(wp, st, e, enc="v18c@1"):
    """E3aH1 yaw estimate per frame (H8all-s1, as live)."""
    o = cache(enc, st)
    f = E3aH1(wp, yaw0=L.base_yaw0(e))
    T = len(e["action_id"])
    yaw, yb1 = np.zeros(T), np.zeros(T)
    seen = np.zeros(T, bool)
    for t in range(T):
        inp = {"pos": o["pos"][t], "vis_prob": o["vis"][t], "dist_cls": o["dist"][t],
               "prev_action_id": int(e["action_id"][t - 1]) if t > 0 else 13,
               "prev_amount_cycles": float(e["amount_cycles"][t - 1]) if t > 0 else 1.0,
               "head_pan_deg": float(e["head_pan_deg"][t]), "head_tilt_deg": float(e["head_tilt_deg"][t])}
        yaw[t] = f.step(inp)["pose_xy_yaw"][2]
        yb1[t] = f.b1.best().x[2]
        seen[t] = bool(((o["vis"][t][4:6] > 0.5) & (abs(float(e["head_pan_deg"][t])) < f.pan_max)).any())
    return yaw, seen, yb1, riding(o, e)


def since_goal(seen):
    out, last = np.zeros(len(seen), int), None
    for t, v in enumerate(seen):
        if v:
            last = t
        out[t] = t - last if last is not None else 10 ** 6
    return out


def riding(o, e):
    """[T] a can (0-3) is seen close (< 0.35 m) at the same bearing (+-5 deg) at t and t+1, head straight: it rides
    along with the robot (in or at the pusher), so it looks like 'no rotation' to anything that uses it as a landmark."""
    T = len(e["action_id"])
    b = np.degrees(np.arctan2(o["pos"][:, :4, 1], o["pos"][:, :4, 0]))
    near = (o["vis"][:, :4] > 0.5) & (o["dist"][:, :4] < 0.35) & (np.abs(e["head_pan_deg"])[:, None] < 7.5)
    out = np.zeros(T, bool)
    out[:-1] = (near[:-1] & near[1:] & (np.abs(b[1:] - b[:-1]) < 5.0)).any(1)
    return out


def replay_rows(e, cip, yaw, seen, yb1, ride):
    """turn steps: (true, E3a, inner E3aB1 increment in the turn direction, cip, goal seen at t+1, riding can,
    E3a yaw error at t < 45 deg)."""
    a, g, ok = e["action_id"].astype(int), e["gt_robot_xy_yaw"], ok_steps(e)
    sg = since_goal(seen)
    out = []
    for t in range(len(a) - 1):
        s = turn_sign(int(a[t]))
        if s and ok[t] and ok[t + 1] and float(e["amount_cycles"][t]) == 1.0:
            d = lambda y: s * math.degrees(wrap(y[t + 1] - y[t]))
            out.append((s * math.degrees(wrap(g[t + 1, 2] - g[t, 2])), d(yaw), bool(cip[t]), bool(seen[t + 1]), d(yb1),
                        bool(ride[t]), abs(math.degrees(wrap(yaw[t] - g[t, 2]))) < 45, int(sg[t])))
    return out


def ride_table(rows):
    """no goal at t+1, E3a not flipped at t: E3a and inner E3aB1 increment, with / without a riding can."""
    out = {}
    for ride in (False, True):
        r = [x for x in rows if not x[3] and x[6] and x[5] == ride]
        if not r:
            continue
        tr, es, b1 = (np.array([x[i] for x in r]) for i in (0, 1, 4))
        out["ride" if ride else "no_ride"] = {
            "n": len(r), "true_med": med(tr), "e3a_med": med(es), "b1_med": med(b1),
            "e3a_ratio": round(float(es.sum() / max(tr.sum(), 1e-6)), 3), "b1_ratio": round(float(b1.sum() / max(tr.sum(), 1e-6)), 3),
            "e3a_under_half": round(float(np.mean(es < 0.5 * tr)), 3), "b1_under_half": round(float(np.mean(b1 < 0.5 * tr)), 3)}
    return out


SINCE = ((0, 5), (5, 15), (15, 30), (30, 10 ** 7))


def since_table(rows):
    """no goal at t+1, E3a not flipped at t: E3a increment / true by steps since the last goal sighting."""
    out = {}
    for lo, hi in SINCE:
        r = [x for x in rows if not x[3] and x[6] and lo <= x[7] < hi]
        if r:
            tr, es = np.array([x[0] for x in r]), np.array([x[1] for x in r])
            out[f"{lo}-{hi if hi < 10 ** 6 else ''}"] = {"n": len(r), "e3a_ratio": round(float(es.sum() / max(tr.sum(), 1e-6)), 3),
                                                       "e3a_under_half": round(float(np.mean(es < 0.5 * tr)), 3)}
    return out


def replay_table(rows):
    out = {}
    for cip in (False, True):
        for sn in (False, True, None):
            r = [x for x in rows if x[2] == cip and (sn is None or x[3] == sn)]
            if not r:
                continue
            tr, es = np.array([x[0] for x in r]), np.array([x[1] for x in r])
            k = f"{'cip' if cip else 'free'}_{'all' if sn is None else 'goal' if sn else 'nogoal'}"
            out[k] = {"n": len(r), "true_med": med(tr), "e3a_med": med(es),
                      "sum_ratio": round(float(es.sum() / max(tr.sum(), 1e-6)), 3),
                      "under_half": round(float(np.mean(es < 0.5 * tr)), 3)}
    return out


def fwd_recent(wp):
    """(5) recent live runs: yaw per FWD / BACK step (no goal at t+1, E3a not flipped): truth, E3a, inner E3aB1."""
    R = {}
    for fp in sorted(glob.glob(EP)):
        st = int(Path(fp).stem.split("_")[-1])
        if not any(lo <= st <= hi for lo, hi in RECENT.values()):
            continue
        e = load(str(st))
        if "gt_valid" not in e:
            continue
        yaw, seen, yb1, _ = replay(wp, str(st), e)
        g, ok, a = e["gt_robot_xy_yaw"], ok_steps(e), e["action_id"].astype(int)
        for t in range(len(a) - 1):
            if a[t] in (1, 2) and ok[t] and ok[t + 1] and not seen[t + 1] and abs(math.degrees(wrap(yaw[t] - g[t, 2]))) < 45:
                d = lambda y: math.degrees(wrap(y[t + 1] - y[t]))
                R.setdefault("FWD" if a[t] == 1 else "BACK", []).append((d(g[:, 2]), d(yaw), d(yb1)))
    out = {}
    for k, v in R.items():
        v = np.array(v)
        out[k] = {"n": len(v), "median_true_e3a_b1": [round(float(x), 2) for x in np.median(v, 0)],
                  "mean_true_e3a_b1": [round(float(x), 2) for x in v.mean(0)]}
    print("fwd_recent", json.dumps(out), flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-replay", action="store_true")
    ap.add_argument("--fwd-recent", action="store_true", help="only part (5): FWD / BACK yaw on the recent live runs")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    wp = str(L.SHARE / "e3a_h8all_v18c@1_s1.pt")
    if a.fwd_recent:
        out = fwd_recent(wp)
        if a.out:
            res = json.loads(Path(a.out).read_text(encoding="utf-8")) if Path(a.out).exists() else {}
            res["fwd_recent"] = out
            Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
        return
    # H8all training set (no hold-out), weights per copy as in main_stack: 2 rotations x 2 x (6 if post-cal)
    tr_old, _, _ = L.episodes()
    s_tr, _, _, _, _ = L.stack_episodes(push=False, live2=True, headlook=True, live_all=True)
    train = [(st, 2 * 2 * (6 if L.post_cal(st) else 1)) for st in tr_old + s_tr]
    recent = []
    for fp in sorted(glob.glob(EP)):
        st = int(Path(fp).stem.split("_")[-1])
        for se, (lo, hi) in RECENT.items():
            if lo <= st <= hi:
                recent.append((str(st), se))
    print(f"train episodes {len(train)}, recent live {len(recent)}", flush=True)
    by_src, mot, rep, agree = {}, {}, {}, [0, 0]
    for st, w, src in [(st, w, source_of(st)) for st, w in train] + [(st, 1, se) for st, se in recent]:
        e = load(st)
        if "gt_valid" not in e or not ok_steps(e).any():
            continue
        rows, cip = steps(e)
        if e["gt_can_in_pusher"] is not None:
            gc = np.asarray(e["gt_can_in_pusher"]).reshape(len(cip), -1)[:, :4].any(1)
            ok = ok_steps(e)
            agree[0] += int((gc[ok] == cip[ok]).sum()); agree[1] += int(ok.sum())
        by_src.setdefault(src, []).append((w, e, cip))
        mot.setdefault(src, []).extend((w, a_, dy, c, sp) for _, a_, dy, c, sp in rows)
        if not a.no_replay:
            rep.setdefault(src, []).extend(replay_rows(e, cip, *replay(wp, st, e)))
    print(f"can in pusher geometric vs gt_can_in_pusher (live): {agree[0]}/{agree[1]}", flush=True)
    res = {"motion_b1": {k: MOTION_B1[k][2] for k in (1, 2, 3, 4)}, "motion_train": MOTION_TRAIN,
           "cip_agree": agree, "sources": {}}
    for src in by_src:
        r = {"episodes": len(by_src[src]), "turns": seg_table(by_src[src]), "motion": motion_table(mot[src])}
        if src in rep:
            r["replay_turn"] = replay_table(rep[src])
            r["replay_ride"] = ride_table(rep[src])
            r["replay_since_goal"] = since_table(rep[src])
        res["sources"][src] = r
        print(src, json.dumps(r), flush=True)
    for name, keys in (("train_all", [s for s in rep if not s.startswith("vd")]), ("vd1_vd3", ["vd1", "vd3"])):
        rr = [x for s in keys for x in rep.get(s, [])]
        if rr:
            res[f"replay_{name}"] = {"ride": ride_table(rr), "since_goal": since_table(rr)}
            print(name, json.dumps(res[f"replay_{name}"]), flush=True)
    tw = [x for s in by_src if not s.startswith("vd") for x in by_src[s]]
    res["train_total"] = seg_table(tw)
    print("train_total", json.dumps(res["train_total"]), flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
