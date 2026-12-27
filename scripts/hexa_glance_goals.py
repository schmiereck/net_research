"""Goal sightings with the head turned (diagnosis 2026-12-27, no forecast): GyroPose drops them (goal_pan_max_deg 7.5), so the
glances to the side cannot repair the pose. How good are they? All live runs with raw pictures; bearing in the robot frame of
v18c@1's position head and, where recorded, of the bearing head b1@0, against the overhead camera. Also: how long the gyro runs
go without a goal in the straight picture, and how often a glance would have shown one.

    python scripts/hexa_glance_goals.py"""
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_turn_diag as TD  # noqa: E402
from hexa_e3a_bench import epfile  # noqa: E402
from hexa_range_eval import load_enc  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

E, _ = load_enc("v18c", 1)
wrap = lambda a: (a + 180) % 360 - 180
GOALS = np.array([[-.75, 0], [.75, 0]])
R, gaps, gl = [], [], []
for f in sorted((hp.ROOT.parent / "HexaPush/data/raw/live_fsm").glob("*.npz"), key=lambda f: int(f.stem.split("_")[-1])):
    s = int(f.stem.split("_")[-1])
    z = np.load(epfile(s), allow_pickle=True)
    T, g, ok = len(z["action_id"]), z["gt_robot_xy_yaw"].astype(float), TD.ok_steps({k: z[k] for k in ("gt_valid", "gt_dt_ms")})
    hd = hp.live_head(np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32))
    with torch.no_grad():
        la = torch.cat([E.latent(torch.from_numpy(z["fovea_rgb"][j:j + 512]), torch.from_numpy(z["periph_rgb"][j:j + 512]), torch.from_numpy(hd[j:j + 512])) for j in range(0, T, 512)])
        pos, vis = E.pos_out(la, torch.from_numpy(hd)).numpy()[:, 4:], torch.sigmoid(E.vis(la)).numpy()[:, 4:]
    pan = z["head_pan_deg"].astype(float)
    b1 = z["percept_bearing"][:, 0, 4:6] if "percept_bearing" in z.files else np.full((T, 2), np.nan)
    tg = np.stack([hp.to_robot(GOALS, g[t]) for t in range(T)])
    tb, tr = np.degrees(np.arctan2(tg[..., 1], tg[..., 0])), np.hypot(tg[..., 0], tg[..., 1])
    pb, pr = np.degrees(np.arctan2(pos[..., 1], pos[..., 0])), np.hypot(pos[..., 0], pos[..., 1])
    for t in np.flatnonzero(ok):
        for k in (0, 1):
            if vis[t, k] > .5:
                inside = abs(wrap(tb[t, k] - pan[t])) < 26.5 + 8
                R.append((s, abs(pan[t]), inside, wrap(pb[t, k] - tb[t, k]), wrap(b1[t, k] - tb[t, k]), 100 * (pr[t, k] - tr[t, k]), tr[t, k]))
    if str(z["stack_e3a"]) == "gyro":
        straight = ((vis > .5) & (np.abs(pan) < 7.5)[:, None]).any(1)
        side = ((vis > .5) & (np.abs(pan) >= 30)[:, None]).any(1)
        e = np.flatnonzero(np.diff(np.r_[0, (~straight).astype(int), 0]))
        for a, b in zip(e[::2], e[1::2]):
            gaps.append(b - a)
            if b - a >= 24:
                gl.append((b - a, int((np.abs(pan[a:b]) >= 30).sum()), int(side[a:b].sum())))
R = np.array(R, float)
q = lambda x: f"n {len(x)} med {np.median(np.abs(x)):.1f} p90 {np.quantile(np.abs(x), .9):.1f} bias {np.median(x):+.1f}" if len(x) >= 10 else f"n {len(x)}"
for nm, lo, hi in (("straight", 0, 7.5), ("8-30", 7.5, 30), ("30-55", 30, 56), ("over 55", 56, 180)):
    m = (R[:, 1] >= lo) & (R[:, 1] < hi)
    if not m.any():
        continue
    print(f"pan {nm}: {int(m.sum())} sightings, goal really in the picture {100 * R[m, 2].mean():.0f} %")
    m &= R[:, 2] == 1
    print("   position head", q(R[m, 3]), "| b1", q(R[m & np.isfinite(R[:, 4]), 4]), "runs", len(np.unique(R[m & np.isfinite(R[:, 4]), 0])), "| range cm", q(R[m, 5]))
g_ = np.array(gl)
print("stretches without a goal in the straight picture:", len(gaps), "| 24 steps or more:", len(g_), "| of these with a glance:", int((g_[:, 1] > 0).sum()),
      "| with a goal seen in a glance:", int((g_[:, 2] > 0).sum()), "| longest", int(g_[:, 0].max()))
