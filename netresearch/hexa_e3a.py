"""E3a space memory (HexaPush SPEC 0.3 section 7.2, e3a_v1): explicit reference E3aB1.

Task-free (SPEC 7.1: E3a does not know task_id). Input per step = one E3aInput dict, output = one E3aState dict.
No gt anywhere. Only arena invariants: goal landmarks (-0.75, 0) / (+0.75, 0), table |x| <= 0.75, |y| <= 0.40.

  f = E3aB1(start="home", yaw0=0.0)        # weak home prior (0, 0, yaw0); yaw0 comes from the caller (E3b knows the task)
  f = E3aB1(start="unanchored")            # 12 yaw hypotheses, pose_valid only after the first goal fix
  s = f.step({"pos": [6,2], "vis_prob": [6], "dist_cls": [6], "prev_action_id": a, "prev_amount_cycles": c,
              "cip_p": [4] (optional), "cip_thr": 0.5})

Motion and noise were calibrated on training series only (LOGBUCH 2026-12-17, N2 baseline).
"""
import math

import numpy as np

GOALS = np.array([[-0.75, 0.0], [0.75, 0.0]])
TABLE = (0.75, 0.40)
PUSH_X = 0.14                    # can centre in the pusher, robot frame
CHI2_2 = 9.21                    # 99 % gate, 2 dof
START = 13                       # prev_action_id at episode start

# (fwd m, left m, yaw deg) per full gait cycle, median of overhead truth on the training series
# vq01-05, vs01-04, vc01-02, vh07-11 (calibrate_motion in scripts/hexa_e3a_bench.py); others as MOTION_LIVE
MOTION_B1 = {
    0: (0.0, 0.0, 0.0), 1: (0.0359, 0.0, -2.05), 2: (-0.0364, -0.0022, 1.8002), 3: (-0.0034, -0.0021, 17.0999),
    4: (0.0032, -0.0007, -17.2002), 5: (0.0249, 0.0004, 3.3999), 6: (0.0241, -0.0004, -6.9998),
    7: (0.0, 0.0, 14.9), 8: (0.0, 0.0, -14.9),
}
NOISE_B1 = {"fwd": 0.4, "yaw": 0.5, "yaw0": 3.0}


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def sig_bearing(k, r):
    """SPEC 7.2 rule 1: near field wide, yellow wider than R/G/B, goals sharpest."""
    if r < 0.22:
        return math.radians(30.0)
    return math.radians(10.0 if k == 3 else 7.0) if k < 4 else math.radians(6.0)


def sig_range(r):
    return 0.03 + 0.08 * r


def meas(pos, dist):
    """Encoder pos [6,2] + range dist [6] -> range, bearing from the robot centre."""
    pos = np.asarray(pos, float)
    b = np.arctan2(pos[:, 1], pos[:, 0])
    dist = np.asarray(dist, float) if dist is not None else np.full(len(pos), np.nan)
    r = np.where(np.isfinite(dist) & (dist > 0), dist, np.hypot(pos[:, 0], pos[:, 1]))
    return r, b


class _EKF:
    """One pose hypothesis with its own can map (world frame, one 2x2 Kalman filter per can)."""

    def __init__(self, x0, P0, motion, noise, goals=True, memory=True):
        self.x, self.P = np.array(x0, float), np.array(P0, float)
        self.motion, self.noise, self.goals, self.memory = motion, noise, goals, memory
        self.valid, self.ll = False, 0.0
        self.m = np.full((4, 2), np.nan)
        self.S = np.tile(np.eye(2), (4, 1, 1))
        self.age = np.full(4, -1)

    def predict(self, a, cyc):
        dx, dy, dyaw = self.motion.get(int(a), (0.0, 0.0, 0.0))
        dx, dy, dyaw = dx * cyc, dy * cyc, math.radians(dyaw) * cyc
        c, s = math.cos(self.x[2]), math.sin(self.x[2])
        F = np.eye(3)
        F[0, 2], F[1, 2] = -s * dx - c * dy, c * dx - s * dy
        self.x = self.x + [c * dx - s * dy, s * dx + c * dy, dyaw]
        self.x[2] = wrap(self.x[2])
        nf, ny = self.noise["fwd"], self.noise["yaw"]
        q = np.diag([(nf * abs(dx)) ** 2 + 0.005 ** 2, (nf * abs(dx)) ** 2 + 0.005 ** 2,
                     (ny * abs(dyaw)) ** 2 + math.radians(self.noise["yaw0"]) ** 2])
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
        d2 = float(z @ np.linalg.solve(S, z))
        if d2 > CHI2_2:
            self.ll -= 0.5 * CHI2_2 + 0.5 * math.log(np.linalg.det(S))
            return False
        self.ll -= 0.5 * d2 + 0.5 * math.log(np.linalg.det(S))
        K = self.P @ H.T @ np.linalg.inv(S)
        self.x = self.x + K @ z
        self.x[2] = wrap(self.x[2])
        self.P = (np.eye(3) - K @ H) @ self.P
        self.valid = True
        return True

    def obs_world(self, k, r, b):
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

    def end_step(self):
        if not self.memory:
            self.m[self.age != 0] = np.nan


class E3aB1:
    """Explicit E3a reference (EKF pose with goal landmarks + per-can Kalman map), SPEC e3a_v1 in/out."""

    def __init__(self, start="home", yaw0=0.0, motion=None, noise=None, goals=True, memory=True,
                 vis_thr=0.5, pusher=False, pan_max=7.5):
        motion, noise = motion or MOTION_B1, noise or NOISE_B1
        if start == "home":
            P0 = np.diag([0.10 ** 2, 0.10 ** 2, math.radians(15) ** 2])
            self.h = [_EKF((0.0, 0.0, yaw0), P0, motion, noise, goals, memory)]
        elif start == "unanchored":
            P0 = np.diag([0.15 ** 2, 0.15 ** 2, math.radians(15) ** 2])
            self.h = [_EKF((0.0, 0.0, wrap(yaw0 + i * math.pi / 6)), P0, motion, noise, goals, memory)
                      for i in range(12)]
        else:
            raise ValueError(start)
        self.start, self.vis_thr, self.pusher, self.pan_max = start, vis_thr, pusher, pan_max

    def best(self):
        return max(self.h, key=lambda f: f.ll)                           # ties -> first (yaw0) hypothesis

    def step(self, inp):
        a = int(inp.get("prev_action_id", START))
        cyc = float(inp.get("prev_amount_cycles", 1.0))
        r, b = meas(inp["pos"], inp.get("dist_cls"))
        seen = np.asarray(inp["vis_prob"]) > self.vis_thr
        if abs(float(inp.get("head_pan_deg", 0.0))) >= self.pan_max:
            # encoder bearings are camera-relative under head pan (v17t; real head turns ~0.6 x the command) -> no fixes
            seen = np.zeros_like(seen)
        cip = inp.get("cip_p")
        kp = -1
        if self.pusher and cip is not None:                              # task-free: strongest colour in the pusher
            kp = int(np.argmax(cip))
            if cip[kp] < float(inp.get("cip_thr", 0.5)):
                kp = -1
        for f in self.h:
            if a != START:
                f.predict(a, cyc)
            if f.goals:
                for g in (0, 1):
                    if seen[4 + g] and 0.15 < r[4 + g] < 1.8:
                        f.goal_update(g, r[4 + g], b[4 + g])
            for k in range(4):
                far = seen[k] and r[k] > 0.30                           # camera sees this colour elsewhere
                if k == kp and not (self.pusher == "veto" and far):
                    f.in_pusher(k)
                elif seen[k] and 0.08 < r[k] < 1.6:
                    f.can_update(k, r[k], b[k])
            f.end_step()
        return self.state()

    def state(self):
        f = self.best()
        valid = f.valid if self.start == "unanchored" else True
        x, P = f.x, f.P
        c, s = math.cos(x[2]), math.sin(x[2])
        Rt = np.array([[c, s], [-s, c]])                                 # world -> body
        known = ~np.isnan(f.m[:, 0])
        body = np.full((4, 2), np.nan, np.float32)
        cb = np.full((4, 2, 2), np.nan, np.float32)
        for k in np.where(known)[0]:
            d = f.m[k] - x[:2]
            body[k] = Rt @ d
            # body covariance: map covariance rotated; pose uncertainty already folded in at observation time
            cb[k] = Rt @ f.S[k] @ Rt.T
        gb = np.stack([Rt @ (g - x[:2]) for g in GOALS]).astype(np.float32)
        conf = np.where(known, np.exp(-np.maximum(f.age, 0) / 30.0), 0.0)
        world = f.m.astype(np.float32) if valid else np.full((4, 2), np.nan, np.float32)
        return {"pose_xy_yaw": x.astype(np.float32), "pose_valid": bool(valid), "cov_pose": P.astype(np.float32),
                "cans_body_xy": body, "cov_cans_body": cb, "cans_world_xy": world,
                "cov_cans_world": f.S.astype(np.float32), "can_conf": conf.astype(np.float32),
                "can_age_steps": f.age.astype(np.int32), "goals_body_xy": gb}
