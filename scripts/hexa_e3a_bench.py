"""E3a space memory (SPEC 0.3 section 7.2/7.5, package N2): offline test bench on real live_fsm episodes with overhead truth.

Explicit baselines (no learning, no gt in the input):
  B0  EKF: pose (x, y, yaw) from MOTION_LIVE x amount_cycles from the home start (0, 0, 0), corrected by the encoder's
      goal sightings (known goals (-0.75, 0) / (+0.75, 0), range-bearing, Mahalanobis gate); can map in world frame,
      one 2x2 Kalman filter per can from range-bearing sightings (colour/near-field dependent bearing noise, SPEC 7.2
      rule 1), pose covariance propagated; target can riding in the pusher follows the pusher (cip head p >= thr).
  O0  as B0 without goal corrections (odometry only).
  M0  no memory: a can is known only while seen (pose as B0).
Input per step = encoder outputs only (pos, vis, range dist_cls, cip p of the live head, head pan); actions as logged.
Metrics (SPEC 7.5) against gt_robot_xy_yaw / gt_cans_xy with the overhead masks; per phase and in view / remembered.

  python scripts/hexa_e3a_bench.py --enc v17t --series vh12,vh13,vh14,vt01,vt02,vt03,vt04 --out results/hexa_e3a_bench.jsonl
"""
import argparse, json, math, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import hexa_overhead_export as ex  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

sys.path.insert(0, r"C:\Users\thomas\Projekte\HexaPush")
try:
    from robot.target_memory import MOTION_LIVE  # noqa: E402
except ImportError:                  # worker PC without HexaPush: only B0 / calibrate_motion need it, not E3aB1 / E3aH1
    MOTION_LIVE = None

GOALS = np.array([[-0.75, 0.0], [0.75, 0.0]])
TABLE = (0.75, 0.40)
PUSH_X = 0.14                    # can centre in the pusher, robot frame
CHI2_2 = 9.21                    # 99 % gate, 2 dof


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def epfile(st):
    """Episode id -> npz path: a live_fsm stamp, or a full path to an npz in the live_fsm format (e.g. sim stack)."""
    if str(st).endswith(".npz"):
        return Path(st)
    return next(ex.EP.glob(f"live_fsm_*_{st}.npz"))


def cache(enc, stamp, encs={}):
    """Encoder outputs for every frame of one episode (cached on the share)."""
    d = hp.share_dir() / f"e3a_cache_{enc}"
    d.mkdir(exist_ok=True)
    f = d / f"{Path(stamp).stem if str(stamp).endswith('.npz') else stamp}.npz"
    if f.exists():
        return dict(np.load(f))
    if enc not in encs:
        from hexa_range_eval import load_enc
        encs[enc] = load_enc(*(enc.split("@")[0], int(enc.split("@")[1])) if "@" in enc else (enc,))
    E, Rg = encs[enc]
    e = np.load(epfile(stamp))
    head = np.stack([e["head_pan_deg"], e["head_tilt_deg"]], -1).astype(np.float32)
    if E.cam_frame:                      # commanded -> actual pan: live, and the sim_s1_v7 stacks (gain 0.60-0.68,
        head = hp.live_head(head)        # HexaPush d43759d); only the older 1:1 sims would need the raw pan
    P, V, R = hp.rng_predict(E, Rg, e["fovea_rgb"], e["periph_rgb"], head)
    import torch
    with torch.no_grad():
        H = E.latent(torch.from_numpy(e["fovea_rgb"]), torch.from_numpy(e["periph_rgb"]), torch.from_numpy(head)).numpy()
    out = {"pos": P.astype(np.float32), "vis": V.astype(np.float32), "dist": R["dist_cls"].astype(np.float32),
           "latent": H.astype(np.float16)}
    np.savez_compressed(f, **out)
    return out


def meas(pos, dist):
    """Encoder pos [6,2] + range dist [6] -> range, bearing from the robot centre (live with_range)."""
    b = np.arctan2(pos[:, 1], pos[:, 0])
    r = np.where(np.isfinite(dist) & (dist > 0), dist, np.hypot(pos[:, 0], pos[:, 1]))
    return r, b


def sig_bearing(k, r):
    if r < 0.22:
        return math.radians(30.0)
    return math.radians(10.0 if k == 3 else 7.0) if k < 4 else math.radians(6.0)


def sig_range(r):
    return 0.03 + 0.08 * r


def calibrate_motion(series):
    """Median ego-motion (fwd m, left m, yaw deg) per action from the overhead truth of the given (training) series."""
    R = {}
    for se in series:
        for st in ex.LATER[se].split():
            d = np.load(epfile(st))
            g, v = d["gt_robot_xy_yaw"], d["gt_valid"] & (np.abs(d["gt_dt_ms"]) <= 60)
            for t in range(len(g) - 1):
                if v[t] and v[t + 1] and float(d["amount_cycles"][t]) == 1.0:
                    c, s_ = math.cos(g[t, 2]), math.sin(g[t, 2])
                    dx = g[t + 1, :2] - g[t, :2]
                    R.setdefault(int(d["action_id"][t]), []).append(
                        (c * dx[0] + s_ * dx[1], -s_ * dx[0] + c * dx[1], math.degrees(wrap(g[t + 1, 2] - g[t, 2]))))
    out = dict(MOTION_LIVE)
    for a in range(1, 9):
        if len(R.get(a, [])) >= 30:
            out[a] = tuple(round(float(x), 4) for x in np.median(np.array(R[a]), 0))
    return out


class B0:
    NOISE = {"fwd": 0.3, "yaw": 0.25, "yaw0": 1.0}
    MOTION = MOTION_LIVE

    def __init__(self, goals=True, memory=True):
        self.goals, self.memory = goals, memory
        self.x = np.zeros(3)
        self.P = np.diag([0.10 ** 2, 0.10 ** 2, math.radians(15) ** 2])
        self.valid = False
        self.m = np.full((4, 2), np.nan)
        self.S = np.tile(np.eye(2), (4, 1, 1))
        self.age = np.full(4, -1)

    def predict(self, a, cyc):
        dx, dy, dyaw = self.MOTION.get(int(a), (0.0, 0.0, 0.0))
        dx, dy, dyaw = dx * cyc, dy * cyc, math.radians(dyaw) * cyc
        c, s = math.cos(self.x[2]), math.sin(self.x[2])
        F = np.eye(3)
        F[0, 2], F[1, 2] = -s * dx - c * dy, c * dx - s * dy
        self.x = self.x + [c * dx - s * dy, s * dx + c * dy, dyaw]
        self.x[2] = wrap(self.x[2])
        nf, ny = self.NOISE["fwd"], self.NOISE["yaw"]
        q = np.diag([(nf * abs(dx)) ** 2 + 0.005 ** 2, (nf * abs(dx)) ** 2 + 0.005 ** 2,
                     (ny * abs(dyaw)) ** 2 + math.radians(self.NOISE["yaw0"]) ** 2])
        Rw = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        self.P = F @ self.P @ F.T + Rw @ q @ Rw.T
        self.age[self.age >= 0] += 1

    def goal_update(self, g, r, b):
        gx, gy = GOALS[g]
        dx, dy = gx - self.x[0], gy - self.x[1]
        q = dx * dx + dy * dy
        rh, bh = math.sqrt(q), wrap(math.atan2(dy, dx) - self.x[2])
        H = np.array([[-dx / rh, -dy / rh, 0], [dy / q, -dx / q, -1]])
        R = np.diag([sig_range(r) ** 2, sig_bearing(4 + g, r) ** 2])
        z = np.array([r - rh, wrap(b - bh)])
        S = H @ self.P @ H.T + R
        if z @ np.linalg.solve(S, z) > CHI2_2:
            return False
        K = self.P @ H.T @ np.linalg.inv(S)
        self.x = self.x + K @ z
        self.x[2] = wrap(self.x[2])
        self.P = (np.eye(3) - K @ H) @ self.P
        self.valid = True
        return True

    def obs_world(self, k, r, b):
        """Range-bearing of can k -> world position and covariance (pose covariance propagated)."""
        th = self.x[2] + b
        w = self.x[:2] + r * np.array([math.cos(th), math.sin(th)])
        J = np.array([[math.cos(th), -r * math.sin(th)], [math.sin(th), r * math.cos(th)]])
        C = J @ np.diag([sig_range(r) ** 2, sig_bearing(k, r) ** 2]) @ J.T
        Jp = np.array([[1, 0, -r * math.sin(th)], [0, 1, r * math.cos(th)]])
        return w, C + Jp @ self.P @ Jp.T

    def can_update(self, k, r, b):
        w, C = self.obs_world(k, r, b)
        if abs(w[0]) > TABLE[0] + 0.1 or abs(w[1]) > TABLE[1] + 0.1:      # arena invariant: off the table
            return
        if not self.memory or np.isnan(self.m[k, 0]):
            self.m[k], self.S[k] = w, C
        else:
            K = self.S[k] @ np.linalg.inv(self.S[k] + C)
            self.m[k] = self.m[k] + K @ (w - self.m[k])
            self.S[k] = (np.eye(2) - K) @ self.S[k]
        self.age[k] = 0

    def in_pusher(self, k):
        c, s = math.cos(self.x[2]), math.sin(self.x[2])
        self.m[k] = self.x[:2] + PUSH_X * np.array([c, s])
        self.S[k] = np.eye(2) * 0.02 ** 2 + self.P[:2, :2]
        self.age[k] = 0

    def forget_unseen(self):
        if not self.memory:
            self.m[self.age != 0] = np.nan


def run_episode(stamp, enc, kind):
    e = np.load(epfile(stamp))
    o = cache(enc, stamp)
    T = len(e["action_id"])
    f = B0(goals=kind != "O0", memory=kind != "M0")
    task = int(e["task_id"][0]) if "task_id" in e.files else -1
    tk = task // 2
    cip_p = e["learned_cip_p"] if "learned_cip_p" in e.files else np.zeros((T, 4))
    thr = float(e["learned_cip_thr"]) if "learned_cip_thr" in e.files else 0.5
    rec = []
    for t in range(T):
        if t > 0:
            f.predict(e["action_id"][t - 1], float(e["amount_cycles"][t - 1]) if "amount_cycles" in e.files else 1.0)
        r, b = meas(o["pos"][t], o["dist"][t])
        b = b + 0.0
        seen = o["vis"][t] > 0.5
        if f.goals:
            for g in (0, 1):
                if seen[4 + g] and 0.15 < r[4 + g] < 1.8:
                    f.goal_update(g, r[4 + g], b[4 + g])
        for k in range(4):
            if k == tk and cip_p[t, k] >= thr and e["phase"][t] != "home":
                f.in_pusher(k)
            elif seen[k] and 0.08 < r[k] < 1.6:
                f.can_update(k, r[k], b[k])
        f.forget_unseen()
        rec.append((f.x.copy(), f.P.copy(), f.valid, f.m.copy(), f.S.copy(), f.age.copy()))
    return e, o, rec


def run_episode_cls(stamp, enc, start):
    """Reference class netresearch.hexa_e3a.E3aB1 (task-free; start 'home' or 'unanchored')."""
    from netresearch.hexa_e3a import E3aB1
    e = np.load(epfile(stamp))
    o = cache(enc, stamp)
    T = len(e["action_id"])
    cip_p = e["learned_cip_p"] if "learned_cip_p" in e.files else None
    thr = float(e["learned_cip_thr"]) if "learned_cip_thr" in e.files else 0.5
    start, _, pm = start.partition(":")
    f = E3aB1(start=start, pusher={"": True, "nopush": False, "veto": "veto"}[pm])
    rec = []
    for t in range(T):
        inp = {"pos": o["pos"][t], "vis_prob": o["vis"][t], "dist_cls": o["dist"][t],
               "prev_action_id": int(e["action_id"][t - 1]) if t > 0 else 13,
               "prev_amount_cycles": float(e["amount_cycles"][t - 1]) if t > 0 and "amount_cycles" in e.files else 1.0,
               "cip_p": None if cip_p is None else cip_p[t], "cip_thr": thr,
               "head_pan_deg": float(e["head_pan_deg"][t])}
        s = f.step(inp)
        rec.append((s["pose_xy_yaw"].astype(float), s["cov_pose"].astype(float), s["pose_valid"],
                    s["cans_world_xy"].astype(float), s["cov_cans_world"].astype(float), s["can_age_steps"]))
    return e, o, rec


def metrics(eps, stamp_bad):
    """SPEC 7.5 metrics over a list of (stamp, e, o, rec)."""
    P, Y, PV, PC, CE, CEr, CR, CC, PH = [], [], [], [], [], [], [], [], []
    for st, e, o, rec in eps:
        g, cans = e["gt_robot_xy_yaw"], e["gt_cans_xy"]
        okp = e["gt_valid"] & (np.abs(e["gt_dt_ms"]) <= 60.0)
        cm = e["gt_cans_valid"].copy()
        for k, f0 in stamp_bad.get(st, {}).items():
            cm[f0:, k] = False
        for t, (x, Pp, valid, m, S, age) in enumerate(rec):
            ph = str(e["phase"][t])
            if okp[t]:
                d = x[:2] - g[t, :2]
                P.append((float(np.hypot(*d)), ph)); Y.append(abs(math.degrees(wrap(x[2] - g[t, 2]))))
                PV.append(valid)
                z = np.r_[d, wrap(x[2] - g[t, 2])]
                PC.append(float(z @ np.linalg.solve(Pp + np.eye(3) * 1e-9, z)) <= 6.25)    # 90 %, 3 dof
            for k in range(4):
                if not (cm[t, k] and okp[t]):
                    continue
                has = not np.isnan(m[k, 0])
                CR.append(has)
                if has:
                    d = m[k] - cans[t, k]
                    err = float(np.hypot(*d))
                    (CE if age[k] == 0 else CEr).append((err, int(age[k])))
                    CC.append(float(d @ np.linalg.solve(S[k] + np.eye(2) * 1e-9, d)) <= 4.61)  # 90 %, 2 dof

    def q(v, p):
        return round(float(np.percentile(v, p)), 3) if len(v) else None
    pe = np.array([p for p, _ in P]); ph = np.array([h for _, h in P])
    ce = np.array([c for c, _ in CE]); cer = np.array([c for c, a in CEr if a <= 15])
    out = {"pose_err_cm_median": q(pe * 100, 50), "pose_err_cm_p90": q(pe * 100, 90),
           "yaw_err_deg_median": q(Y, 50), "yaw_err_deg_p90": q(Y, 90),
           "pose_valid_share": round(float(np.mean(PV)), 3), "pose_cov90": round(float(np.mean(PC)), 3),
           "n_pose": len(pe)}
    for name in ("capture", "home"):
        sel = ph == name
        out[f"pose_err_cm_median_{name}"] = q(pe[sel] * 100, 50)
        out[f"pose_err_cm_p90_{name}"] = q(pe[sel] * 100, 90)
    out.update({"can_err_cm_median_in_view": q(ce * 100, 50), "can_err_cm_p90_in_view": q(ce * 100, 90),
                "can_err_cm_median_remembered": q(cer * 100, 50), "can_err_cm_p90_remembered": q(cer * 100, 90),
                "can_known_share": round(float(np.mean(CR)), 3), "can_cov90": round(float(np.mean(CC)), 3) if CC else None,
                "n_can": len(CR), "n_in_view": len(ce), "n_remembered15": len(cer)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--enc", default="v17t")
    ap.add_argument("--series", required=True)
    ap.add_argument("--kinds", nargs="+", default=["B0", "O0", "M0"])
    ap.add_argument("--out", default=None)
    ap.add_argument("--calib", default="", help="comma list of TRAINING series: recalibrate the per-action motion (B1)")
    ap.add_argument("--noise", default="", help="fwd,yaw,yaw0 process noise (default 0.3,0.25,1.0)")
    a = ap.parse_args()
    if a.calib:
        B0.MOTION = calibrate_motion(a.calib.split(","))
        print("motion", B0.MOTION, flush=True)
    if a.noise:
        B0.NOISE = dict(zip(("fwd", "yaw", "yaw0"), map(float, a.noise.split(","))))
    stamps = [s for se in a.series.split(",") for s in ex.LATER[se].split()]
    bad = {"1797451140": {3: 16}}
    for kind in a.kinds:
        eps = []
        for st in stamps:
            if kind.startswith("E3a:"):
                e, o, rec = run_episode_cls(st, a.enc, kind.split(":", 1)[1])
            else:
                e, o, rec = run_episode(st, a.enc, kind)
            eps.append((st, e, o, rec))
        row = {"kind": kind, "enc": a.enc, "series": a.series, "n_eps": len(eps), "calib": a.calib,
               "noise": B0.NOISE, **metrics(eps, bad)}
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
