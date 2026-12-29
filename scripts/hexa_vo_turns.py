"""Turn per step from the pictures alone (TurnVO, setting of the acceptance, table per action where the picture says nothing) for every live
run with raw pictures; for hexa_nogyro_pose.py. Local, stores numbers only. System python (needs cv2).
    python scripts/hexa_vo_turns.py --out results/hexa_vo_turns.npz"""
import argparse, glob, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hexa_vo_dev import HX, one, truth  # noqa: E402

SET = "120,150,8,3"

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="results/hexa_vo_turns.npz"); ap.add_argument("--procs", type=int, default=6); a = ap.parse_args()
    F = [f for f in sorted(glob.glob(str(HX / "raw" / "live_fsm" / "*.npz"))) if truth(f) is not None]
    E, table = [truth(f) for f in F], {}
    for e in E:                                                  # median turn of the action over the OTHER runs
        for k in np.unique(e["a"]):
            x = np.concatenate([q["true"][(q["a"] == k) & (q["cyc"] == 1)] for q in E if q["run"] != e["run"]]); x = x[np.isfinite(x)]
            if len(x) >= 5:
                table[e["run"], int(k)] = float(np.median(x))
    with Pool(a.procs) as p:
        R = p.map(one, [(f, table, [SET]) for f in F], chunksize=1)
    D = {k: np.concatenate([r[k] for r in R]) for k in ("run", "t", "true", "gyro", "table", f"{SET}|cam", f"{SET}|cam|ok")}
    np.savez_compressed(a.out, run=D["run"], t=D["t"], true=D["true"], gyro=D["gyro"], table=D["table"], cam=D[f"{SET}|cam"], ok=D[f"{SET}|cam|ok"])
    print(len(F), "runs", len(D["t"]), "steps, picture valid", round(float(D[f"{SET}|cam|ok"].mean()), 3))
