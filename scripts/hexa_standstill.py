"""Step 2b: does the robot stand still although it walks? HighLevel's definition (ProveNet 978b0c1,
experiments/hexa_standstill) built again independently, plus measures that take the robot's turn out first.
Diagnosis without forecast; local only, scores only; system python (needs cv2).

Window: pictures t .. t+3, actions t .. t+2 all forward or arc (1, 5, 6), head at rest (<= 0.1 deg), overhead camera valid
in all four. Truth = straight way / 3: stands < 0.5 cm, walks > 1.8 cm per step, between left out. Gap = distance to the
nearest rail line. Runs from 1798000000 on with gyro.

Measures (small = stands):
  rows      HighLevel: mean |F[t+3] - F[t]|, fovea rows 16-31, all columns
  core      the same, only the evenly spaced core columns 8-39
  gyro      core, the later picture moved sideways by the gyro's turn first (1 cell = 0.535 deg)
  best      core, moved by whatever sideways shift (up to 16 cells) fits best: no gyro needed
  flow      raw pictures only: SIFT matches, turn = densest window (hexa_vo), then the median movement left over (deg)

    python scripts/hexa_standstill.py --out results/hexa_standstill.json
    python scripts/hexa_standstill.py --accept --out results/hexa_standstill_accept.json      (fixed threshold, new runs only)
"""
import argparse, glob, json, math, sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "netresearch"))     # not the package: that needs torch
from hexa_vo import TurnVO, densest  # noqa: E402
from hexa_vo_check import HX, pan_actual  # noqa: E402

CELL = math.degrees(math.atan(3 / (120 / math.tan(math.radians(20.5)))))
TH = {"best": 7.4, "rows": 14.0}                              # fixed before the acceptance runs (HighLevel's 14 for rows)
ONE = 1798186132                                              # the run with 191 of the 274 standstills
MEAS = ("rows", "core", "gyro", "best", "flow")


def shifted(a, b, s):
    """mean |a - b| over the overlap when b's content is moved back by s cells (content went right for a left turn)"""
    s = int(round(s))
    if abs(s) > 20:
        return np.nan
    x, y = (a[..., :32 - s], b[..., s:]) if s >= 0 else (a[..., -s:], b[..., :32 + s])
    return float(np.abs(x - y).mean())


def one(f):
    cv2.setNumThreads(1)
    st, rows = int(Path(f).stem.split("_")[-1]), []
    with np.load(f) as z:
        if not {"gt_robot_xy_yaw", "gyro_angle", "dry_run"} <= set(z.files) or bool(z["dry_run"]):
            return rows
        g, v, a = z["gt_robot_xy_yaw"].astype(float), z["gt_valid"].astype(bool), z["action_id"].astype(int)
        pan, tilt, gy = z["head_pan_deg"].astype(float), z["head_tilt_deg"].astype(float), z["gyro_angle"].astype(float)
        F = z["fovea_rgb"][:, :, 16:32].astype(np.float32)
    raw = glob.glob(str(HX / "raw" / "live_fsm" / f"*{st}.npz"))
    J = where = None
    if raw:
        with np.load(raw[0]) as q:
            J, o, where = q["jpeg"], q["offsets"], {int(s): i for i, s in enumerate(q["step"])}
    vo, seen = TurnVO(160, 300), {}

    def look(t):
        if t not in seen:
            im = cv2.cvtColor(cv2.imdecode(J[o[where[t]]:o[where[t] + 1]], cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
            seen[t] = vo._look(im, float(pan_actual(pan[t])), tilt[t])
        return seen[t]

    def flow(t, u):
        if J is None or t not in where or u not in where:
            return np.nan
        (az0, el0, d0), (az1, el1, d1) = look(t), look(u)
        if d0 is None or d1 is None or len(d0) < 2 or len(d1) < 2:
            return np.nan
        m = [q[0] for q in cv2.BFMatcher().knnMatch(d0, d1, k=2) if len(q) == 2 and q[0].distance < 0.75 * q[1].distance]
        i, j = np.array([q.queryIdx for q in m], int), np.array([q.trainIdx for q in m], int)
        az, el = az0[i] - az1[j], el1[j] - el0[i]
        k = np.abs(el) < 6
        turn, n = densest(az[k])
        return float(np.median(np.hypot(az[k] - turn, el[k]))) if k.sum() >= 8 else np.nan

    for t in range(len(a) - 3):
        u = t + 3
        if not v[t:u + 1].all() or not np.isin(a[t:u], (1, 5, 6)).all() or np.ptp(pan[t:u + 1]) > 0.1:
            continue
        way = 100 * math.hypot(*(g[u, :2] - g[t, :2])) / 3
        A, B, turn = F[t][..., 8:40], F[u][..., 8:40], gy[u] - gy[t]
        rows.append({"run": st, "t": t, "way": way, "gap": min(0.75 - abs(g[t, 0]), 0.40 - abs(g[t, 1])), "turn": abs(turn),
                     "rows": float(np.abs(F[u] - F[t]).mean()), "core": shifted(A, B, 0),
                     "gyro": shifted(A, B, turn / CELL) if np.isfinite(turn) else np.nan,
                     "best": min(shifted(A, B, s) for s in range(-16, 17)), "flow": flow(t, u)})
    return rows


def auc(s, w):
    return float((s[:, None] < w[None]).mean() + 0.5 * (s[:, None] == w[None]).mean()) if len(s) and len(w) else np.nan


def table(D, sel):
    """one row per measure on the SAME windows (finite in every measure asked for)"""
    S, W, out = sel & (D["way"] < 0.5), sel & (D["way"] > 1.8), {}
    both = [r for r in np.unique(D["run"]) if (S & (D["run"] == r)).sum() >= 3 and (W & (D["run"] == r)).sum() >= 3]
    for k in MEAS:
        x = D[k]
        if not np.isfinite(x[S | W]).all():
            continue
        found, lim = np.full(len(x), np.nan), []
        for r in np.unique(D["run"]):                         # threshold with 5 % false alarms from the OTHER runs
            o = W & (D["run"] != r)
            if o.sum() >= 20:
                lim.append(np.quantile(x[o], 0.05))
                found[D["run"] == r] = x[D["run"] == r] < lim[-1]
        inrun = [auc(x[S & (D["run"] == r)], x[W & (D["run"] == r)]) for r in both]
        out[k] = {"auc": round(auc(x[S], x[W]), 3), "auc_in_run_mean": round(float(np.mean(inrun)), 3) if inrun else None,
                  "auc_in_run_min": round(float(np.min(inrun)), 3) if inrun else None,
                  "auc_in_run": {int(r): round(q, 2) for r, q in zip(both, inrun)}}
        if np.isfinite(found[S | W]).all():
            out[k].update({"found%": round(100 * float(found[S].mean()), 1), "false%": round(100 * float(found[W].mean()), 1),
                           "threshold_min_max": [round(float(min(lim)), 1), round(float(max(lim)), 1)]})
    return {"stands": int(S.sum()), "stand_runs": len(np.unique(D["run"][S])), "walks": int(W.sum()), "runs_with_both": len(both), "m": out}


def accept(D, path):
    """new runs only, near the rail, fixed thresholds; counts first, scores only with enough cases"""
    near = D["gap"] < 0.26
    S, W = near & (D["way"] < 0.5), near & (D["way"] > 1.8)
    n = {int(r): int((S & (D["run"] == r)).sum()) for r in np.unique(D["run"][S])}
    out = {"runs": len(np.unique(D["run"])), "stands_by_run": n, "stands": int(S.sum()), "walks": int(W.sum())}
    out["enough"] = bool(S.sum() >= 20 and len(n) >= 4 and max(n.values()) <= 0.5 * S.sum() and W.sum() >= 100)
    if out["enough"]:
        for k, th in TH.items():
            x = D[k]
            out[k] = {"threshold": th, "auc": round(auc(x[S], x[W]), 3), "found%": round(100 * float((x[S] < th).mean()), 1),
                      "false%": round(100 * float((x[W] < th).mean()), 1)}
    print(json.dumps(out, indent=1))
    if path:
        Path(path).write_text(json.dumps(out, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--last-run", type=int, default=1798269768)
    ap.add_argument("--accept", action="store_true")
    ap.add_argument("--cutoff", type=int, default=1798269768, help="last run seen during development")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    F = [f for f in sorted(glob.glob(str(HX / "episodes" / "live_fsm" / "live_fsm_*.npz")))
         if Path(f).stem[-10:].isdigit() and (int(Path(f).stem[-10:]) > a.cutoff if a.accept else 1798000000 <= int(Path(f).stem[-10:]) <= a.last_run)]
    with Pool(a.procs) as p:
        R = [r for q in p.imap(one, F, chunksize=1) for r in q]
    if not R:
        raise SystemExit("no windows")
    D = {k: np.array([r[k] for r in R]) for k in R[0]}
    if a.accept:
        return accept(D, a.out)
    al, fl = np.isfinite(D["gyro"]), np.isfinite(D["flow"])
    near, rest = D["gap"] < 0.26, D["run"] != ONE
    out = {"windows": len(R), "runs": len(np.unique(D["run"])), "stands": int((D["way"] < .5).sum()), "walks": int((D["way"] > 1.8).sum()),
           "stands_in_one_run": int(((D["way"] < .5) & ~rest).sum()), "gyro_shift_missing": int((~al).sum())}
    for n, s in (("near_without_one_run", near & rest), ("near_without_one_run_turn<=3", near & rest & (D["turn"] <= 3)),
                 ("near_without_one_run_turn>3", near & rest & (D["turn"] > 3)), ("near_one_run", near & ~rest)):
        out[n] = table(D, s)
        out[n + "_raw"] = table(D, s & fl & al)
        out[n + "_raw"]["windows_lost%"] = round(100 * float(1 - (s & fl & al).sum() / max(1, s.sum())), 1)
    for k, v in out.items():
        if isinstance(v, dict):
            print(k, {q: x for q, x in v.items() if q != "m"})
            for q, x in v["m"].items():
                print("   ", q.ljust(5), x)
        else:
            print(k, v)
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
