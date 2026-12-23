"""Re-score RL eval episodes with the strict goal check of ProveNet wiki/20 §4 (2026-12-23): the target can's edge at
most 10 cm in front of the goal board (HexaPush bench/sim_obstacle._goal_gap; target 5 cm), from the end positions that
netresearch.hexa_rl now stores per episode (cans_end, tc, tg).

    python scripts/hexa_rl_goalgap.py results/hexa_rl_episodes_v6.jsonl v5_240,v2_nominal_400,v2_stress_400 >> results/hexa_rl_goalgap.jsonl
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netresearch import hexa_rl  # noqa: E402

hexa_rl.hexapush()
from bench.sim_obstacle import _goal_gap  # noqa: E402


def main():
    rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
    for r in rows:
        if "cans_end" not in r:
            continue
        gap, ok = _goal_gap(r["cans_end"][r["tc"]], r["tg"])
        r["gap_cm"], r["strict_ok"] = gap, ok
    # rows of one eval call are consecutive (120 = 2 seeds x 30 episodes x slip / no slip); labels name the blocks
    labels = sys.argv[2].split(",") if len(sys.argv) > 2 else []
    blocks = [rows[i:i + 120] for i in range(0, len(rows), 120)]
    out = []
    for b in blocks:
        res = {"policy": b[0]["policy"], "noise": b[0]["noise"], "n": len(b),
               "label": labels[len(out)] if len(out) < len(labels) else ""}
        for name, sel in (("slip", [r for r in b if r["slip"]]), ("noslip", [r for r in b if not r["slip"]]), ("all", b)):
            g = np.array([r["gap_cm"] for r in sel])
            res[name] = {"strict_ok": round(float(np.mean([r["strict_ok"] for r in sel])), 4),
                         "gap_le5": round(float(np.mean(g <= 5)), 4), "gap_le10": round(float(np.mean(g <= 10)), 4),
                         "gap_median": round(float(np.median(g)), 1),
                         "in_goal_old": round(float(np.mean([r["in_goal"] for r in sel])), 4),
                         "delivered_old": round(float(np.mean([r["delivered"] for r in sel])), 4)}
        print(json.dumps(res))
        out.append(res)
    return out


if __name__ == "__main__":
    main()
