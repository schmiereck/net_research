"""E3a models on held-out live series of e3a_stack_live, split into steps with the head panned (|commanded pan| >=
7.5 deg) and straight ahead. Each model runs on its own encoder (E3aH1 weights read pan_max from the state_dict).

  python scripts/hexa_e3a_series_eval.py --series vh6 \
      --models H4a-s1=v17t:e3a_h4a_v17t_s1.pt H6-s1=v18c@1:e3a_h6_v18c@1_s1.pt B1=v17t:b1 --out results/x.jsonl
"""
import argparse, json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_learn as L  # noqa: E402
from hexa_e3a_bench import metrics  # noqa: E402
from netresearch.hexa_e3a import E3aB1, E3aH1  # noqa: E402

KEYS = L.KEYS + ["n_pose"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="+", default=["vh6"])
    ap.add_argument("--models", nargs="+", required=True, help="name=enc:weights (weights 'b1' = E3aB1)")
    ap.add_argument("--yvs", type=float, default=1.5)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    ser = L.live_series()
    sts = [str(next((L.SHARE / "e3a_stack_live").glob(f"live_fsm_*_{s}.npz"))) for s, v in sorted(ser.items())
           if v in a.series]
    print(f"{len(sts)} episodes of {a.series}", flush=True)
    for spec in a.models:
        name, rest = spec.split("=")
        enc, w = rest.split(":", 1)
        if w == "b1":
            mk = lambda y: E3aB1(start="home", yaw0=y)
        else:
            wp = str(L.SHARE / w) if not Path(w).is_absolute() else w
            mk = lambda y, wp=wp: E3aH1(wp, yaw0=y, yaw_var_scale=a.yvs)
        eps = [L.run_class(mk, st, enc, False) for st in sts]
        row = {"series": a.series, "model": name, "enc": enc, "weights": w, "n_eps": len(sts)}
        for part in ("all", "panned", "straight"):
            sel = []
            for st, e, o, rec in eps:
                e = dict(e)
                pan = np.abs(e["head_pan_deg"]) >= 7.5
                if part != "all":
                    e["gt_valid"] = e["gt_valid"] & (pan if part == "panned" else ~pan)
                sel.append((st, e, o, rec))
            m = metrics(sel, L.BAD)
            row[part] = {k: v for k, v in m.items() if k in KEYS}
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
