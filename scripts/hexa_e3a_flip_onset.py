"""Diagnosis (no forecast) for H9: where the E3a yaw flips on vd1 + vd3 begin. Per weights file and run with a flip
(>= 3 valid steps in a row with yaw error > 45 deg, as in hexa_e3a_drop_eval.py): onset step, steps since the last
goal sighting, goal seen in the 3 steps before, turn steps among the 5 before, yaw error 3 steps before and its jump.
Runs that do not start at home (SPEC start yaw 0 / pi does not hold) are flagged; the vd1_vd3 numbers of the acceptance
are repeated on home starts only.

    python scripts/hexa_e3a_flip_onset.py --weights e3a_h8all_v18c@1_s1.pt e3a_h9_v18c@1_s0.pt e3a_h9_v18c@1_s1.pt \
        --out results/hexa_e3a_flip_onset.json
"""
import argparse, json, math, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_drop_eval as V  # noqa: E402
import hexa_e3a_learn as L  # noqa: E402
import hexa_e3a_turn_diag as D  # noqa: E402


def onset(e, ye, ok, seen):
    n, t0 = 0, None
    for t in range(len(ye)):
        if not ok[t]:
            continue
        n = n + 1 if ye[t] > 45 else 0
        if n == 1:
            t0 = t
        if n >= 3:
            a, sg, tb = e["action_id"].astype(int), D.since_goal(seen), max(t0 - 3, 0)
            return {"t0": int(t0), "T": len(ye), "since_goal": int(min(sg[t0], 9999)),
                    "goal_in_last3": bool(seen[tb:t0 + 1].any()),
                    "turns_last5": int(np.isin(a[max(t0 - 5, 0):t0], L.TURNS).sum()),
                    "err_before": round(float(ye[tb]), 1), "jump3": round(float(ye[t0] - ye[tb]), 1)}
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", nargs="+", required=True)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    sts = V.recent(("vd1", "vd3"))
    eps = {st: D.load(st) for st in sts}
    home = [st for st in sts if L.home_start(eps[st])]
    starts = {st: {"home": st in home, "gt_yaw0_deg": round(math.degrees(float(eps[st]["gt_robot_xy_yaw"][0, 2])), 1),
                   "spec_yaw0_deg": round(math.degrees(L.base_yaw0(eps[st])), 1)} for st in sts}
    res = {"runs": len(sts), "home_runs": len(home), "starts": starts, "weights": {}}
    print(json.dumps({k: v for k, v in starts.items() if not v["home"]}), flush=True)
    for w in a.weights:
        wp = str(L.SHARE / w)
        rows = {}
        for st in sts:
            pose, seen = V.run(wp, st, eps[st])
            _, ye, ok = V.errs(eps[st], pose)
            r = onset(eps[st], ye, ok, seen)
            if r is not None:
                rows[st] = r
                print(w, st, json.dumps(r), flush=True)
        hm, _ = V.live_set(wp, home)
        print(w, "vd1_vd3_home", json.dumps(hm), flush=True)
        res["weights"][w] = {"onsets": rows, "vd1_vd3_home": hm}
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
