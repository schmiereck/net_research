"""Real ego-motion per action with / without a can in the pusher (overhead truth), live push series vs earlier runs.

Per step t -> t+1 (both gt_valid, |gt_dt_ms| <= 60, amount_cycles 1): body-frame (fwd m, left m, dyaw deg) of the
executed action. Groups: carrying = gt_can_in_pusher.any() at t; near_rail = robot centre within 0.15 m of a side rail
(|y| > 0.25) or end rail (|x| > 0.60). Stall = FORWARD / ARC with |fwd| < 0.01 m.

  python scripts/hexa_push_motion.py [--out results/hexa_push_motion.json]
"""
import argparse, json, math, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import hexa_overhead_export as ex  # noqa: E402

SHARE = Path(r"C:\Users\thomas\OneDrive\Dokumente\#Projekte\NetResearch\data\hexapush")
PUSH = ("vg1", "vg2", "vg3", "vc1")
NAMES = {1: "FORWARD", 2: "BACKWARD", 3: "TURN_L", 4: "TURN_R", 5: "ARC_L", 6: "ARC_R"}


def steps(f):
    d = np.load(f)
    g = d["gt_robot_xy_yaw"]; ok = d["gt_valid"] & (np.abs(d["gt_dt_ms"]) <= 60)
    cip = d["gt_can_in_pusher"] if "gt_can_in_pusher" in d.files else np.zeros((len(g), 4), bool)
    cyc = d["amount_cycles"] if "amount_cycles" in d.files else np.ones(len(g))
    out = []
    for t in range(len(g) - 1):
        a = int(d["action_id"][t])
        if a not in NAMES or not (ok[t] and ok[t + 1]) or float(cyc[t]) != 1.0:
            continue
        c, s = math.cos(g[t, 2]), math.sin(g[t, 2])
        dx = g[t + 1, :2] - g[t, :2]
        yaw = math.degrees((g[t + 1, 2] - g[t, 2] + math.pi) % (2 * math.pi) - math.pi)
        rail = abs(g[t, 1]) > 0.25 or abs(g[t, 0]) > 0.60
        out.append((a, bool(np.asarray(cip[t]).any()), rail, c * dx[0] + s * dx[1], -s * dx[0] + c * dx[1], yaw))
    return out


def summary(rows):
    r = np.array([x[3:] for x in rows]) if rows else np.zeros((0, 3))
    if not len(r):
        return None
    q = lambda v, p: round(float(np.percentile(v, p)), 4)
    return {"n": len(r), "fwd_med": q(r[:, 0], 50), "fwd_p10": q(r[:, 0], 10), "fwd_p90": q(r[:, 0], 90),
            "left_med": q(r[:, 1], 50), "yaw_med": q(r[:, 2], 50), "yaw_p10": q(r[:, 2], 10), "yaw_p90": q(r[:, 2], 90),
            "stall_share": round(float(np.mean(np.abs(r[:, 0]) < 0.01)), 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    man = json.load(open(SHARE / "e3a_stack_live" / "manifest.json"))
    push = [next((SHARE / "e3a_stack_live").glob(f"live_fsm_*_{e['stamp']}.npz")) for e in man["episodes"]
            if e["series"] in PUSH]
    ref = []                                  # earlier live runs (fang automaton + home stack), excluding the push series
    for se, sts in ex.LATER.items():
        if se.startswith("v"):
            ref += [next(ex.EP.glob(f"live_fsm_*_{st}.npz")) for st in sts.split()]
    ref += [next((SHARE / "e3a_stack_live").glob(f"live_fsm_*_{e['stamp']}.npz")) for e in man["episodes"]
            if e["series"] not in PUSH]
    P = [x for f in push for x in steps(f)]
    R = [x for f in ref for x in steps(f)]
    res = {"n_push_eps": len(push), "n_ref_eps": len(ref)}
    for a_id, nm in NAMES.items():
        for src, rows in (("push", P), ("ref", R)):
            for carry in (False, True):
                for rail in (False, True):
                    sel = [x for x in rows if x[0] == a_id and x[1] == carry and x[2] == rail]
                    sm = summary(sel)
                    if sm and sm["n"] >= 5:
                        key = f"{nm}|{src}|{'carry' if carry else 'free'}|{'rail' if rail else 'open'}"
                        res[key] = sm
                        print(key, sm, flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
