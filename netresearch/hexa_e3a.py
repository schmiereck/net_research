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
YAW_VAR_SCALE = 1.5          # standard since 2026-12-18 (E3aH1): yaw variance of the learned pose x 1.5 (validation, LOGBUCH)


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
        self.gate = None                     # (chi2, n): outlier gate on can sightings, relocate after n rejects in a row
        self.rej = np.zeros(4, int)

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
        elif self.gate is not None and (w - self.m[k]) @ np.linalg.solve(self.S[k] + C, w - self.m[k]) > self.gate[0]:
            self.rej[k] += 1                 # sighting does not fit the remembered can: misread or the can was moved
            if self.rej[k] < self.gate[1]:
                return
            self.m[k], self.S[k] = w, C      # persistent: the can is elsewhere now
        else:
            K = self.S[k] @ np.linalg.inv(self.S[k] + C)
            self.m[k] = self.m[k] + K @ (w - self.m[k])
            self.S[k] = (np.eye(2) - K) @ self.S[k]
        self.rej[k] = 0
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
                 vis_thr=0.5, pusher=False, pan_max=7.5, can_gate=None):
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
        for f in self.h:
            f.gate = can_gate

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
        return make_state(f.x, f.P, f.m, f.S, f.age, valid)


def make_state(x, P, m, S, age, valid):
    """Pose, map and ages -> SPEC 7.2 E3aState dict."""
    c, s = math.cos(x[2]), math.sin(x[2])
    Rt = np.array([[c, s], [-s, c]])                                     # world -> body
    known = ~np.isnan(m[:, 0])
    body = np.full((4, 2), np.nan, np.float32)
    cb = np.full((4, 2, 2), np.nan, np.float32)
    for k in np.where(known)[0]:
        body[k] = Rt @ (m[k] - x[:2])
        cb[k] = Rt @ S[k] @ Rt.T          # map covariance rotated; pose uncertainty already folded in at observation
    gb = np.stack([Rt @ (g - x[:2]) for g in GOALS]).astype(np.float32)
    conf = np.where(known, np.exp(-np.maximum(age, 0) / 30.0), 0.0)
    world = m.astype(np.float32) if valid else np.full((4, 2), np.nan, np.float32)
    return {"pose_xy_yaw": np.asarray(x, np.float32), "pose_valid": bool(valid), "cov_pose": np.asarray(P, np.float32),
            "cans_body_xy": body, "cov_cans_body": cb, "cans_world_xy": world,
            "cov_cans_world": np.asarray(S, np.float32), "can_conf": conf.astype(np.float32),
            "can_age_steps": np.asarray(age, np.int32), "goals_body_xy": gb}


# ---------------------------------------------------------------- learned pose (N2, LOGBUCH 2026-12-17)

def h1_features(r, b, vp, seen, a, c, pan, tilt, yaw0, b1):
    """Per-step input of the learned E3a (G1 features + E3aB1 state, 49 + 27). r/b/vp/seen [6], b1 = E3aB1 state."""
    s = seen.astype(np.float32)
    obj = np.stack([s, s * np.minimum(r, 2.0), s * np.cos(b), s * np.sin(b), vp], -1).reshape(-1)
    oh = np.zeros(14, np.float32)
    oh[min(int(a), 13)] = 1
    g1 = np.r_[obj, oh, c, pan / 60, tilt / 60, math.cos(yaw0), math.sin(yaw0)].astype(np.float32)
    x = b1["pose_xy_yaw"]
    known = ~np.isnan(b1["cans_world_xy"][:, 0])
    cw = np.nan_to_num(b1["cans_world_xy"])
    sd = np.sqrt(np.stack([b1["cov_cans_world"][:, 0, 0], b1["cov_cans_world"][:, 1, 1]], -1)) * known[:, None]
    bf = np.r_[x[:2], math.cos(x[2]), math.sin(x[2]), np.sqrt(np.diag(b1["cov_pose"])),
               cw.reshape(-1), known, np.minimum(sd, 1.0).reshape(-1)].astype(np.float32)
    return np.nan_to_num(g1), np.nan_to_num(bf)


def make_net(nin, hid=160):
    import torch.nn as nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.inp = nn.Sequential(nn.Linear(nin, hid), nn.ReLU())
            self.gru = nn.GRU(hid, hid, batch_first=True)
            self.out = nn.Linear(hid, 4 + 3 + 8 + 8)

        def forward(self, x, h0=None):
            h, hn = self.gru(self.inp(x), h0)
            y = self.out(h)
            return {"xy": y[..., 0:2], "cs": y[..., 2:4], "lvp": y[..., 4:7].clamp(-12, 2),
                    "cans": y[..., 7:15].unflatten(-1, (4, 2)),
                    "lvc": y[..., 15:23].unflatten(-1, (4, 2)).clamp(-12, 2), "h": hn}
    return Net()


class E3aH1:
    """Hybrid E3a: pose + diagonal covariance from the learned H1 GRU (inputs: v17t outputs, actions, E3aB1 state),
    can map explicit (per-can 2x2 Kalman as in E3aB1, fed with the H1 pose and its covariance). Home start only.
    Weights: share e3a_h1_<enc>_s<seed>.pt (scripts/hexa_e3a_learn.py --save)."""

    def __init__(self, weights, yaw0=0.0, pan_max=None, vis_thr=0.5, can_gate=None, yaw_var_scale=YAW_VAR_SCALE,
                 motion=None):
        import torch
        self.torch = torch
        sd = torch.load(weights, map_location="cpu")
        pm = sd.pop("pan_max", None)          # weights trained with another pan gate carry it (camera-frame encoders)
        if pan_max is None:
            pan_max = float(pm) if pm is not None else 7.5
        self.net = make_net(sd["inp.0.weight"].shape[1])
        self.net.load_state_dict(sd)
        self.net.eval()
        self.b1 = E3aB1(start="home", yaw0=yaw0, pan_max=pan_max, vis_thr=vis_thr,
                        motion=MOTION_B1 if motion is None else motion)   # motion: table of the E3aB1 input
        self.map = _EKF((0.0, 0.0, yaw0), np.eye(3) * 1e-4, MOTION_B1, NOISE_B1)
        self.map.gate = can_gate             # only the output map; the B1 state fed to the GRU stays as in training
        self.yaw_var_scale = yaw_var_scale   # H2 yaw variance is ~1.2-1.6x too small on validation (home phase)
        self.h, self.yaw0, self.pan_max, self.vis_thr = None, yaw0, pan_max, vis_thr

    def step(self, inp):
        a = int(inp.get("prev_action_id", START))
        c = float(inp.get("prev_amount_cycles", 1.0)) if a != START else 0.0
        pan = float(inp.get("head_pan_deg", 0.0))
        tilt = float(inp.get("head_tilt_deg", 0.0))
        r, b = meas(inp["pos"], inp.get("dist_cls"))
        vp = np.asarray(inp["vis_prob"], float)
        seen = (vp > self.vis_thr) & (abs(pan) < self.pan_max)
        pos = np.stack([r * np.cos(b), r * np.sin(b)], -1)
        s1 = self.b1.step({"pos": pos, "vis_prob": np.where(seen, 0.9, 0.1), "dist_cls": r, "prev_action_id": a,
                           "prev_amount_cycles": c, "head_pan_deg": 0.0})
        g1, bf = h1_features(r, b, vp, seen, a, c, pan, tilt, self.yaw0, s1)
        with self.torch.no_grad():
            o = self.net(self.torch.from_numpy(np.r_[g1, bf])[None, None], self.h)
        self.h = o["h"]
        xy, cs = o["xy"][0, 0].numpy().astype(float), o["cs"][0, 0].numpy().astype(float)
        f = self.map
        f.x = np.r_[xy, math.atan2(cs[1], cs[0])]
        f.P = np.diag(o["lvp"][0, 0].exp().numpy().astype(float))
        f.P[2, 2] *= self.yaw_var_scale
        f.age[f.age >= 0] += 1
        for k in range(4):
            if seen[k] and 0.08 < r[k] < 1.6:
                f.can_update(k, r[k], b[k])
        return make_state(f.x, f.P, f.m, f.S, f.age, True)


class E3aBridge:
    """Restart of the learned E3a at a pose given from outside (after FAILED; user via HighLevel 2026-12-23: hints from
    outside are allowed). No training: E3aH1 cannot take a position (its GRU starts at the learned home start), only
    the yaw via yaw0 (LOGBUCH 2026-12-23, re-anchoring diagnosis). So for the first `switch` steps the output is an
    E3aB1 started at the given pose; E3aH1 runs alongside from the same moment (yaw0 = given yaw, inner E3aB1 at the
    given pose) and is blended in linearly over `blend` steps, after which it alone gives the pose.
    The can map is dropped at the reset and rebuilt from sightings with the output pose (after a flip it lies in the
    wrong frame); cans given with the pose ([4] of [x, y] table frame or None) enter it as just seen.
    The given pose is the pose at the NEXT frame: the first step ignores prev_action (the robot stands)."""

    def __init__(self, weights, pose, cov=None, yaw_var_scale=YAW_VAR_SCALE, switch=None, blend=None, can_gate=None,
                 cans=None):
        x0 = np.asarray(pose, float)
        sd = np.asarray(cov if cov is not None else BRIDGE_COV, float)
        self.h1 = E3aH1(weights, yaw0=float(x0[2]), yaw_var_scale=yaw_var_scale, can_gate=can_gate)
        self.h1.b1.h[0].x = x0.copy()
        self.h1.map.x = x0.copy()
        self.pan_max, self.vis_thr = self.h1.pan_max, self.h1.vis_thr
        self.b1 = E3aB1(start="home", yaw0=float(x0[2]), pan_max=self.pan_max, vis_thr=self.vis_thr)
        self.b1.h[0].x, self.b1.h[0].P = x0.copy(), np.diag(sd ** 2)
        self.map = _EKF(x0, np.diag(sd ** 2), MOTION_B1, NOISE_B1)
        self.map.gate = can_gate
        seed_cans(self.map, cans)
        self.switch = BRIDGE_SWITCH if switch is None else int(switch)
        self.blend = BRIDGE_BLEND if blend is None else int(blend)
        self.k = 0

    def step(self, inp):
        if self.k == 0:
            inp = dict(inp, prev_action_id=START)
        sb, sh = self.b1.step(inp), self.h1.step(inp)
        w = min(max((self.k - self.switch) / max(self.blend, 1), 0.0), 1.0) if self.k >= self.switch else 0.0
        xb, xh = sb["pose_xy_yaw"].astype(float), sh["pose_xy_yaw"].astype(float)
        x = np.r_[(1 - w) * xb[:2] + w * xh[:2], wrap(xb[2] + w * wrap(xh[2] - xb[2]))]
        P = (1 - w) * sb["cov_pose"].astype(float) + w * sh["cov_pose"].astype(float)
        f = self.map
        f.x, f.P = x, P
        f.age[f.age >= 0] += 1
        r, b = meas(inp["pos"], inp.get("dist_cls"))
        seen = (np.asarray(inp["vis_prob"], float) > self.vis_thr) & (abs(float(inp.get("head_pan_deg", 0.0))) < self.pan_max)
        for k in range(4):
            if seen[k] and 0.08 < r[k] < 1.6:
                f.can_update(k, r[k], b[k])
        self.k += 1
        return make_state(f.x, f.P, f.m, f.S, f.age, True)


def seed_cans(f, cans, sd=0.05):
    """Cans given from outside (table frame, None = unknown) -> map of one _EKF as just seen; others stay unknown."""
    if cans is None:
        return
    for k, c in enumerate(list(cans)[:4]):
        if c is not None and np.all(np.isfinite(np.asarray(c, float))):
            f.m[k] = np.asarray(c, float)
            f.S[k] = np.eye(2) * sd ** 2 + f.P[:2, :2]
            f.age[k] = 0


class GoalGate:
    """Goal identity close to the board comes from memory (HighLevel 2026-12-23; LOGBUCH 'Tor A als Tor B gelesen'):
    a sighting of goal g closer than `near` m is masked (vis -> 0, i.e. not seen, for the GRU and the inner E3aB1 alike)
    when the current pose puts g farther than `far` m away and the other goal closer than `far` m. Exits: the pose is
    doubtful (yaw sd > sd_exit rad), or more than n_exit sightings were masked since the last ordinary goal sighting."""

    def __init__(self, near=0.6, far=1.0, n_exit=None, sd_exit=None, vis_thr=0.5):
        self.near, self.far, self.n_exit, self.sd_exit, self.vis_thr = near, far, n_exit, sd_exit, vis_thr
        self.reset()

    def reset(self):
        self.run, self.n_masked = 0, 0

    def apply(self, inp, state):
        """inp: E3aInput dict of this frame, state: the last E3aState (None at the start) -> inp (copied if masked)."""
        if state is None or not state.get("pose_valid", True):
            return inp
        vis = np.asarray(inp["vis_prob"], float)
        r, _ = meas(inp["pos"], inp.get("dist_cls"))
        xy = np.asarray(state["pose_xy_yaw"], float)[:2]
        dg = np.hypot(*(GOALS - xy).T)
        sd_yaw = math.sqrt(max(float(np.asarray(state["cov_pose"])[2, 2]), 0.0))
        out = None
        for g in (0, 1):
            if not vis[4 + g] > self.vis_thr:
                continue
            if 0.0 < r[4 + g] < self.near and dg[g] > self.far and dg[1 - g] < self.far:
                if (self.sd_exit is not None and sd_yaw > self.sd_exit) or \
                        (self.n_exit is not None and self.run >= self.n_exit):
                    continue                                   # exit: take the sighting
                self.run += 1
                self.n_masked += 1
                if out is None:
                    out = vis.copy()
                out[4 + g] = 0.0
            else:
                self.run = 0
        return inp if out is None else dict(inp, vis_prob=out)


BRIDGE_COV = (0.10, 0.10, math.radians(15))   # default sd of a pose given from outside (m, m, rad)
BRIDGE_SWITCH, BRIDGE_BLEND = 15, 20          # chosen on the 31 live runs (LOGBUCH 2026-12-23, hexa_e3a_reanchor --bridge)


# ---------------------------------------------------------------- policy_server ops (hexa_e3a_reset / hexa_e3a_step)

def default_weights(encoder):
    """Standard since 2026-12-18 (user via the architect): H2-s0 (H1 retrained with planner-stack episodes);
    fallback H1-s1 when no H2 exists for this encoder."""
    from netresearch import hexa_percept as hp
    h2 = hp.share_dir() / f"e3a_h2_{encoder}_s0.pt"
    return h2 if h2.exists() else hp.share_dir() / f"e3a_h1_{encoder}_s1.pt"



class E3aServer:
    """Wraps a hexa_code.Reader (encoder with range head) and one E3a instance for the policy server.
    kind: "h1" (E3aH1, weights trained for this encoder), "b1" (E3aB1 home), "b1_unanchored"."""

    def __init__(self, reader, encoder, kind="h1", weights=None, yaw_var_scale=None, goal_gate=None):
        """goal_gate: None (off, as before) or GoalGate kwargs, e.g. {"near": 0.6, "far": 1.0, "sd_exit": 0.5}."""
        self.gate = GoalGate(**goal_gate) if goal_gate else None
        self.last = None
        if reader.Rg is None:
            raise ValueError("E3a needs an encoder with the range head (v16 on)")
        self.rd, self.kind = reader, kind
        self.weights = str(weights or default_weights(encoder))
        self.yaw_var_scale = float(YAW_VAR_SCALE if yaw_var_scale is None else yaw_var_scale)
        if kind == "h1":
            from pathlib import Path
            if not Path(self.weights).exists():
                raise FileNotFoundError(f"no E3aH1 weights for encoder {encoder}: {self.weights}")
        self.reset(0.0)

    def reset(self, yaw0=0.0, pose=None, cov=None, cans=None):
        """pose None: start as always (yaw0). pose [x, y, yaw rad] (+ cov sd [m, m, rad], + cans [4] of [x, y] or
        None) from outside: E3aBridge for h1, E3aB1 at that pose for b1 / b1_unanchored."""
        if pose is None and cans is not None:
            raise ValueError("cans only together with pose")
        self.last = None
        if self.gate is not None:
            self.gate.reset()
        if pose is not None:
            if self.kind == "h1":
                self.f = E3aBridge(self.weights, pose, cov, yaw_var_scale=self.yaw_var_scale, cans=cans)
            elif self.kind in ("b1", "b1_unanchored"):
                self.f = E3aB1(start="home", yaw0=float(pose[2]))
                sd = np.asarray(cov if cov is not None else BRIDGE_COV, float)
                self.f.h[0].x, self.f.h[0].P = np.asarray(pose, float), np.diag(sd ** 2)
                seed_cans(self.f.h[0], cans)
            else:
                raise ValueError(self.kind)
            return
        if self.kind == "h1":
            self.f = E3aH1(self.weights, yaw0=yaw0, yaw_var_scale=self.yaw_var_scale)
        elif self.kind == "b1":
            self.f = E3aB1(start="home", yaw0=yaw0)
        elif self.kind == "b1_unanchored":
            self.f = E3aB1(start="unanchored", yaw0=yaw0)
        else:
            raise ValueError(self.kind)

    def step(self, fov, per, head, prev_action, prev_cycles=1.0):
        """One frame: fov [3,48,48] u8, per [3,16,16] u8, head [2] (pan, tilt deg, commanded) -> E3aState dict."""
        P, V, R = self.rd.rng(fov[None], per[None], np.asarray(head, np.float32)[None])
        inp = {"pos": P[0], "vis_prob": V[0], "dist_cls": R["dist_cls"][0],
               "prev_action_id": int(prev_action), "prev_amount_cycles": float(prev_cycles),
               "head_pan_deg": float(head[0]), "head_tilt_deg": float(head[1])}
        if self.gate is None:
            return self.f.step(inp)
        self.last = self.f.step(self.gate.apply(inp, self.last))
        return self.last
