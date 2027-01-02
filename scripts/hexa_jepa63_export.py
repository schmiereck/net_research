"""Pictures in motion for step 6.3b (PLAN_JEPA_63B.md), without any label: jepa63_u48.npz on the share. Frames of the 47 learning runs with
raw pictures and of the older live runs with an episode file, both from real_enc61_u48.npz; pairs (frame t, frame t + 1) with the action, its
amount, the head's movement and the gyro's turn. Only 48x48 / 16x16 cuts. Nothing of "Auswahl" or of the test runs: asserted.

    python scripts/hexa_jepa63_export.py"""
import glob, sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from netresearch import hexa_percept as hp  # noqa: E402

HX, LEARN = hp.ROOT.parent / "HexaPush" / "data", 1798401424


def motion(st, files, head):
    """per step t of one run: action, amount, gyro turn to t + 1 (deg, left positive), gyro valid"""
    with np.load(files[st]) as e:
        a = e["action_id"].astype(np.int64); n = len(a)
        am = e["amount_cycles"].astype(np.float32) if "amount_cycles" in e.files else np.ones(n, np.float32)
        gy = e["gyro_angle"].astype(float) if "gyro_angle" in e.files else np.full(n, np.nan)
    d = np.append(np.diff(gy), np.nan)
    return a, np.nan_to_num(am, nan=1.0), np.nan_to_num(d).astype(np.float32), np.isfinite(d)


def pairs(run, frame, head, files):
    """-> i, j (frame indices), u [n, 21]: one-hot action (16), amount, head pan / tilt movement / 60, gyro turn (rad), gyro valid"""
    at = {(r, t): k for k, (r, t) in enumerate(zip(run, frame))}
    M = {r: motion(r, files, head) for r in np.unique(run)}
    i, j, u = [], [], []
    for k, (r, t) in enumerate(zip(run, frame)):
        q = at.get((r, t + 1))
        if q is None:
            continue
        a, am, gy, ok = (x[t] for x in M[r])
        v = np.zeros(21, np.float32); v[a] = 1; v[16] = am; v[17:19] = (head[q] - head[k]) / 60; v[19:] = np.radians(gy), ok
        i.append(k); j.append(q); u.append(v)
    return np.array(i), np.array(j), np.stack(u)


def main():
    files = {Path(f).stem[-10:]: f for f in glob.glob(str(HX / "episodes" / "live_fsm" / "*.npz"))}
    raw = {Path(f).stem[-10:] for f in glob.glob(str(HX / "raw" / "live_fsm" / "*.npz"))}
    with np.load(hp.share_dir() / "real_enc61_u48.npz") as z:
        k = np.isin(z["run"], list(files))
        run, frame, head = z["run"][k], z["frame"][k], hp.live_head(z["head"][k])
        assert max(int(r) for r in np.unique(run)) <= LEARN
        i, j, u = pairs(run, frame, head, files)
        new = np.isin(run[i], list(raw))
        np.savez_compressed(hp.share_dir() / "jepa63_u48.npz", fov=z["fov"][k], per=z["per"][k], head=head, run=run, frame=frame, i=i, j=j, u=u, new=new)
    print("frames", k.sum(), "pairs", len(i), "of them from runs with raw pictures", new.sum(), "with gyro", int(u[:, 20].sum()), "runs", len(np.unique(run)),
          "actions", {a: int(n) for a, n in enumerate(u[:, :16].sum(0)) if n}, "amount not 1:", int((u[:, 16] != 1).sum()), "gyro turn per action, median deg",
          {a: round(float(np.degrees(np.median(u[(u[:, a] > 0) & (u[:, 20] > 0), 19]))), 1) for a in range(16) if ((u[:, a] > 0) & (u[:, 20] > 0)).sum() > 20})


if __name__ == "__main__":
    main()
