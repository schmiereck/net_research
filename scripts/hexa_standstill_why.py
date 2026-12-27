"""Why does the aligned standstill measure miss most of the deliberately stalled windows? Diagnosis without forecast, after
the verdict (2b not accepted). Three measures on the same windows; threshold = 5 % false alarms on the development runs
near the rail, then applied unchanged to the runs after 1798269768.
  best    as judged (sideways shift only)
  updown  additionally up to 4 cells up or down (the body bobs while it walks on the spot)
  light   as updown, after taking out the mean brightness difference per colour channel

    python scripts/hexa_standstill_why.py --out results/hexa_standstill_why.json
"""
import argparse, glob, json, math
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import hexa_standstill as H
from hexa_standstill_split import PROVOKED


def fit(a, b, up, light):
    """smallest mean |a - b| over sideways shifts to 16 and vertical shifts to `up` cells; a = rows 16-31, b = all rows"""
    best = (np.inf, 0, 0)
    for d in range(-up, up + 1):
        c = b[:, 16 + d:32 + d]
        for s in range(-16, 17):
            x, y = (a[..., :32 - s], c[..., s:]) if s >= 0 else (a[..., -s:], c[..., :32 + s])
            q = x - y
            if light:
                q = q - q.mean((1, 2), keepdims=True)
            best = min(best, (float(np.abs(q).mean()), d, s))
    return best


def one(f):
    st, rows = int(Path(f).stem[-10:]), []
    with np.load(f) as z:
        if not {"gt_robot_xy_yaw", "gyro_angle", "dry_run"} <= set(z.files) or bool(z["dry_run"]):
            return rows
        g, v, a, pan = z["gt_robot_xy_yaw"].astype(float), z["gt_valid"].astype(bool), z["action_id"].astype(int), z["head_pan_deg"].astype(float)
        F = z["fovea_rgb"][..., 8:40].astype(np.float32)
    for t in range(len(a) - 3):
        u = t + 3
        if not v[t:u + 1].all() or not np.isin(a[t:u], (1, 5, 6)).all() or np.ptp(pan[t:u + 1]) > 0.1:
            continue
        way, gap = 100 * math.hypot(*(g[u, :2] - g[t, :2])) / 3, min(0.75 - abs(g[t, 0]), 0.40 - abs(g[t, 1]))
        if gap >= 0.26 or 0.5 <= way <= 1.8:
            continue
        A = F[t][:, 16:32]
        m = {"best": fit(A, F[u], 0, False), "updown": fit(A, F[u], 4, False), "light": fit(A, F[u], 4, True)}
        rows.append({"run": st, "t": t, "stand": way < 0.5, "d": m["updown"][1], **{k: q[0] for k, q in m.items()}})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    F = [f for f in sorted(glob.glob(str(H.HX / "episodes" / "live_fsm" / "live_fsm_*.npz")))
         if Path(f).stem[-10:].isdigit() and int(Path(f).stem[-10:]) >= 1798000000]
    with Pool(a.procs) as p:
        R = [r for q in p.imap(one, F, chunksize=1) for r in q]
    D = {k: np.array([r[k] for r in R]) for k in R[0]}
    new, S, prov = D["run"] > 1798269768, D["stand"], np.isin(D["run"], PROVOKED)
    dev = ~new & (D["run"] != H.ONE)
    out = {"dev": [int((dev & S).sum()), int((dev & ~S).sum())], "new": [int((new & S).sum()), int((new & ~S).sum())],
           "updown_cells_stand_provoked": sorted(D["d"][new & S & prov].tolist()), "updown_cells_stand_natural": sorted(D["d"][new & S & ~prov].tolist())}
    for k in ("best", "updown", "light"):
        x = D[k]
        th = float(np.quantile(x[dev & ~S], 0.05))
        out[k] = {"threshold": round(th, 1), "dev_auc": round(H.auc(x[dev & S], x[dev & ~S]), 3), "dev_found%": round(100 * float((x[dev & S] < th).mean()), 1),
                  "new_auc": round(H.auc(x[new & S], x[new & ~S]), 3), "new_found": int((x[new & S] < th).sum()), "new_false": int((x[new & ~S] < th).sum()),
                  "new_found_provoked": int((x[new & S & prov] < th).sum()), "new_found_natural": int((x[new & S & ~prov] < th).sum()),
                  "provoked_values": [round(float(q), 1) for q in x[new & S & prov]]}
    for k, v in out.items():
        print(k, json.dumps(v))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
