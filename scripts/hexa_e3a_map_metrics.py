"""Live E3a can-map metrics with the exact metric code of HexaPush tools/measure_e3a_foreign_noise.py (bc2fece).

The State-Env (RLPushEnv + e3a_noise_v2) and the pixel sim were compared on these metrics by antigravity
(data/hexapush/e3a_foreign_noise_pixel.json). This script adds the third, decisive reference: the live runs.
Per live episode of the e3a_stack_live share: offline replay of the E3a weights (E3aH1, as hexa_e3a_noise_fit.py) gives
the pose and the can map per step; truth from the overhead camera. Steps without valid truth (robot or any can,
|gt_dt| > 60 ms) are skipped and break the jump chain. Foreign = every can except safety_target_can.

    python scripts/hexa_e3a_map_metrics.py --series vh8 vh9s vh10 --out results/e3a_map_metrics_live.json
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_learn as L  # noqa: E402
from netresearch.hexa_e3a import E3aH1  # noqa: E402
from netresearch.hexa_rl import hexapush  # noqa: E402


def live_metrics(series, weights, enc="v18c@1"):
    hexapush()
    from tools.measure_e3a_foreign_noise import _new_rec, _record_step, summarize_noise_rec
    ser = L.live_series()
    stamps = sorted(s for s, v in ser.items() if v in series)
    rec_f, rec_t = _new_rec(), _new_rec()
    for st in stamps:
        f = str(next((L.SHARE / "e3a_stack_live").glob(f"live_fsm_*_{st}.npz")))
        d = np.load(f)
        _, _, _, rec = L.run_class(lambda y: E3aH1(str(L.SHARE / weights), yaw0=y, yaw_var_scale=1.5), f, enc, False)
        ok = d["gt_valid"] & (np.abs(d["gt_dt_ms"]) <= 60) & d["gt_cans_valid"].all(1)
        tc = int(d["safety_target_can"])
        prev = {}
        for t, (x, P, valid, m, S, age) in enumerate(rec):
            if not ok[t] or not valid:
                prev = {}
                continue
            m = np.asarray(m, float)
            known = np.isfinite(m).all(1)
            _record_step(rec_t, rec_f, prev, tc, d["gt_robot_xy_yaw"][t].astype(float),
                         d["gt_cans_xy"][t].astype(float), np.asarray(x, float), m, known, np.asarray(age))
        rec_f["episodes"] += 1
        rec_t["episodes"] += 1
    return {"foreign": summarize_noise_rec(rec_f), "target": summarize_noise_rec(rec_t),
            "source": {"series": list(series), "episodes": len(stamps), "e3a": f"offline replay {weights} on {enc}"}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="+", default=["vh8", "vh9s", "vh10"])
    ap.add_argument("--weights", default="e3a_h8all_v18c@1_s1.pt")
    ap.add_argument("--enc", default="v18c@1")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    res = live_metrics(a.series, a.weights, a.enc)
    s = json.dumps(res, indent=1)
    print(s)
    if a.out:
        Path(a.out).write_text(s)


if __name__ == "__main__":
    main()
