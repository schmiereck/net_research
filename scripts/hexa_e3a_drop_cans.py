"""Diagnosis (no forecast) for H9: does E3aH1 hold its yaw better in goal-free stretches when a known, unmoved can is
in view? Per weights file, on the sim validation windows of hexa_e3a_drop_eval.py (same seeds and placement) and on
the natural blind stretches (>= 20 frames without a goal) of the live sets there:

  frame level   yaw error of valid frames inside the stretches, split by 'known can in view' at that frame:
                a can 0-3 with vis > 0.8 (head |pan| < pan_max), seen with vis > 0.8 before in the run, moved < 3 cm
                since its first such sighting (ground truth), not in the pusher (geometric)
  window level  stretches with >= 30 % such frames vs < 30 %: yaw error at the stretch end (median, > 45 share) and
                recovery within 5 steps after the next goal sighting (as in hexa_e3a_drop_eval.py)

    python scripts/hexa_e3a_drop_cans.py --weights e3a_h8all_v18c@1_s1.pt e3a_h9_v18c@1_s0.pt e3a_h9_v18c@1_s1.pt \
        --out results/hexa_e3a_drop_cans.json
"""
import argparse, json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_drop_eval as V  # noqa: E402
import hexa_e3a_learn as L  # noqa: E402
import hexa_e3a_turn_diag as D  # noqa: E402
from hexa_e3a_bench import cache  # noqa: E402

PAN_MAX, VIS, MOVED, SHARE = 65.0, 0.8, 0.03, 0.3


def per_can_in_pusher(e):
    g, c = e["gt_robot_xy_yaw"], e["gt_cans_xy"]
    d = c[:, :4] - g[:, None, :2]
    co, si = np.cos(g[:, 2])[:, None], np.sin(g[:, 2])[:, None]
    bx, by = co * d[..., 0] + si * d[..., 1], -si * d[..., 0] + co * d[..., 1]
    return (bx - D.FRONT > 0) & (bx - D.FRONT < D.DEPTH) & (np.abs(by) < D.HALF_W)


def known_can(st, e):
    """[T] bool: a known, unmoved can (not in the pusher) is seen at t."""
    o = cache(V.ENC, st)
    T = len(e["action_id"])
    head = np.abs(e["head_pan_deg"].astype(float)) < PAN_MAX
    vis = (o["vis"][:, :4] > VIS) & head[:, None] & e["gt_cans_valid"][:, :4]
    cip = per_can_in_pusher(e)
    out = np.zeros(T, bool)
    for k in range(4):
        ts = np.flatnonzero(vis[:, k])
        if len(ts) < 2:
            continue
        p0 = e["gt_cans_xy"][ts[0], k]
        moved = np.hypot(*(e["gt_cans_xy"][:, k] - p0).T) >= MOVED
        sel = vis[:, k] & ~moved & ~cip[:, k]
        sel[: ts[0] + 1] = False
        out |= sel
    return out


def windows_of(m):
    win, t0 = [], None
    for t, v in enumerate(list(m) + [False]):
        if v and t0 is None:
            t0 = t
        elif not v and t0 is not None:
            if t < len(m):
                win.append((t0, t))
            t0 = None
    return win


def collect(wp, items):
    """items: (st, e, mask or None). -> frame rows (yaw err, can) and window rows (can share, end err, rec steps)."""
    fr, wr = [], []
    for st, e, m in items:
        pose, seen = V.run(wp, st, e, mask=m)
        _, ye, ok = V.errs(e, pose)
        kc = known_can(st, e)
        win = windows_of(m) if m is not None else V.natural_windows(seen)
        for t0, t1 in win:
            sel = ok[t0:t1]
            if sel.sum() < 5:
                continue
            fr += [(float(y), bool(c)) for y, c, o in zip(ye[t0:t1], kc[t0:t1], sel) if o]
            share = float(kc[t0:t1][sel].mean())
            rec = V.recoveries(ye, ok, seen, [(t0, t1)])
            if rec:
                wr.append((share, rec[0][0], rec[0][1]))
    return fr, wr


def summ_frames(fr):
    out = {}
    for name, flag in (("can", True), ("no_can", False)):
        y = np.array([r[0] for r in fr if r[1] == flag])
        out[name] = None if not len(y) else {"n": len(y), "yaw_med": round(float(np.median(y)), 1),
                                              "yaw45": round(float(np.mean(y > 45)), 3),
                                              "yaw20": round(float(np.mean(y < 20)), 3)}
    return out


def summ_windows(wr):
    out = {}
    for name, f in (("can_ge30", lambda s: s >= SHARE), ("can_lt30", lambda s: s < SHARE)):
        rr = [r for r in wr if f(r[0])]
        if not rr:
            out[name] = None
            continue
        end = np.array([r[1] for r in rr])
        st = np.array([r[2] if r[2] is not None else V.CAP for r in rr], float)
        out[name] = {"n": len(rr), "end_yaw_med": round(float(np.median(end)), 1),
                     "end_yaw45": round(float(np.mean(end > 45)), 3), "within5": round(float(np.mean(st <= 5)), 3)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", nargs="+", required=True)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    _, s_va, _, _, _ = L.stack_episodes(push=False, live2=True, headlook=True, live_all=True)
    sim_val = [f for f in s_va if "e3a_stack_sim" in f]
    sim = []
    for i, f in enumerate(sim_val):
        e = D.load(f)
        sim.append((f, e, L.drop_windows(e["action_id"], np.random.default_rng(777 + i), p_turn=0.8, n_len=(20, 60))))
    live_sts = (V.recent(("vd1", "vd3")) + V.recent(("vd2",)) + V.manifest_stamps(("vh8", "vh9s", "vh10"))
                + V.manifest_stamps(L.LIVE_AB))
    live = []
    for st in live_sts:
        e = D.load(st)
        if "gt_valid" in e and D.ok_steps(e).any():
            live.append((st, e, None))
    res = {"params": {"vis": VIS, "moved_m": MOVED, "pan_max": PAN_MAX, "window_share": SHARE},
           "n_sim_episodes": len(sim), "n_live_runs": len(live), "weights": {}}
    for w in a.weights:
        wp = str(L.SHARE / w)
        row = {}
        for dom, items in (("sim_drop", sim), ("live_natural", live)):
            fr, wr = collect(wp, items)
            row[dom] = {"frames": summ_frames(fr), "windows": summ_windows(wr)}
            print(w, dom, json.dumps(row[dom]), flush=True)
        res["weights"][w] = row
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
