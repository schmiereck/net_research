"""Raw encoder measurements on live E3a episodes against the overhead truth: per colour, range and bearing error of
sightings as E3a uses them (vis > 0.5, |pan| < 7.5 deg), from the E3a caches (hexa_e3a_bench.cache).

  python scripts/hexa_e3a_meas.py --encs v17t v18c@1 --sets live_push_test live_ab live_stack
"""
import argparse, json, math, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
from hexa_e3a_bench import cache, epfile, meas, wrap  # noqa: E402
import hexa_e3a_learn as L  # noqa: E402


def episode_errors(st, enc):
    e = np.load(epfile(st))
    o = cache(enc, st)
    g, cans = e["gt_robot_xy_yaw"], e["gt_cans_xy"]
    okp = e["gt_valid"] & (np.abs(e["gt_dt_ms"]) <= 60.0)
    cm = e["gt_cans_valid"]
    out = []
    for t in range(len(g)):
        if not okp[t] or abs(e["head_pan_deg"][t]) >= 7.5:
            continue
        r, b = meas(o["pos"][t], o["dist"][t])
        for k in range(4):
            if o["vis"][t][k] <= 0.5 or not cm[t, k]:
                continue
            d = cans[t, k] - g[t, :2]
            c, s = math.cos(g[t, 2]), math.sin(g[t, 2])
            x, y = c * d[0] + s * d[1], -s * d[0] + c * d[1]
            rt, bt = math.hypot(x, y), math.atan2(y, x)
            out.append((k, rt, r[k] - rt, math.degrees(wrap(b[k] - bt))))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--encs", nargs="+", default=["v17t", "v18c@1"])
    ap.add_argument("--sets", nargs="+", default=["live_push_test", "live_ab", "live_stack"])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    _, _, s_te, _, _ = L.stack_episodes(live2=True)
    sets = {"live_push_test": L.stack_episodes.live_new, "live_ab": L.stack_episodes.live_ab, "live_stack": s_te}
    for sname in a.sets:
        for enc in a.encs:
            E = np.array([x for st in sets[sname] for x in episode_errors(st, enc)])
            row = {"set": sname, "enc": enc, "n": int(len(E))}
            for lab, m in (("all", np.ones(len(E), bool)), ("near<0.3", E[:, 1] < 0.3), ("mid", (E[:, 1] >= 0.3) & (E[:, 1] < 0.7)),
                           ("far>=0.7", E[:, 1] >= 0.7)):
                if m.sum() == 0:
                    continue
                row[lab] = {"n": int(m.sum()), "range_bias_cm": round(100 * float(np.median(E[m, 2])), 1),
                            "range_abs_cm": round(100 * float(np.median(np.abs(E[m, 2]))), 1),
                            "bear_abs_deg": round(float(np.median(np.abs(E[m, 3]))), 1),
                            "bear_gt15": round(float((np.abs(E[m, 3]) > 15).mean()), 3)}
            print(json.dumps(row), flush=True)
            if a.out:
                with open(a.out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
