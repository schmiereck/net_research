"""HexaPush S2b-1 (PLAN_TRAINER section 10 "HexaPush"): broad perception for the can game, the analogue of R3b at the arm.

An encoder E reads one observation of the shared simulation (HexaPush sim_s1_v3: fovea uint8[3,48,48], periphery
uint8[3,16,16], head pan / tilt) and is trained to say where things are relative to the robot: for each of the 4 cans
and the 2 goals its position (x forward, y left, metres, robot frame) and whether it lies in the camera's field of
view. The labels come from the simulation's gt_* fields (labels only, never an input; SPEC 5.2), as the hand cell did
for R3b. No action, task or success labels. E's 128-d latent is the state the later world model / planner (S2b-2, S2c)
work on.

Data: babble episodes in <share>/data/hexapush/<data> (own experience, random actions, safety shield on), split by
episode = scene (last 10 % held out); s1_babble_v3: 300 x <=300 steps, s1_babble_short_v3: 3000 x <=30 steps.
S2b-1b: photometric augmentation (cmd run, default on; --no-aug) and the check also on the first 10 % of the
training episodes (memorising shows as a gap). Check: on held-out frames, in view: median position error and fraction within
5 / 10 cm, per distance bin; visibility accuracy. Real check (cmd real, local): the 7 calibration frames of the real
RaspClaws (HexaPush data/calib, red can = can 0 at 0.085 + {0.20, 0.40, 0.60} m ahead of the body centre, and in the
pusher at about 0.13 m): predicted position and visibility of can 0.

    python -m netresearch.jobs submit --module hexa_percept --workers 1 hexa_percept -- --updates 30000
    python -m netresearch.hexa_percept real
"""
import argparse
import glob
import json
import math
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
CAM_X, CAM_Z = 0.035, 0.13               # SPEC v0.1.3
FOVY, PITCH = 41.0, -4.5                 # sim_s1_v2 fit
HFOV = 2 * math.degrees(math.atan(math.tan(math.radians(FOVY / 2)) * 4 / 3))
N_OBJ = 6                                # cans 0..3, goals 0..1
LAT = 128
# Camera-frame encoders (v18, 2026-12-19): the net never sees the pan angle; its position head says where things are
# relative to the HEAD (camera frame, rotated about the robot centre), and pos_out() turns that analytically into the
# robot frame with the ACTUAL head pan. v17 ignored its pan input (sim and live bearing error ~ -1.0 x actual pan).
# The real head turns less than commanded: actual pan relative to command 0, median over 56 000 live_fsm frames with
# the overhead head marker (2026-12-19); beyond +-30 deg linear with gain 0.61.
PAN_CMD = np.array([-30.0, -15.0, 0.0, 15.0, 30.0])
PAN_ACT = np.array([-18.6, -9.4, 0.0, 7.0, 18.4])
PAN_GAIN_OUT = 0.61


def pan_actual(cmd):
    """Commanded head pan (deg, live robot) -> actual head pan (deg)."""
    c = np.asarray(cmd, np.float64)
    a = np.interp(c, PAN_CMD, PAN_ACT)
    a = np.where(c > PAN_CMD[-1], PAN_ACT[-1] + PAN_GAIN_OUT * (c - PAN_CMD[-1]), a)
    a = np.where(c < PAN_CMD[0], PAN_ACT[0] + PAN_GAIN_OUT * (c - PAN_CMD[0]), a)
    return a.astype(np.float32)


def live_head(head):
    """[n,2] (commanded pan, tilt) of the live robot -> (actual pan, tilt) for camera-frame encoders."""
    h = np.array(head, np.float32, copy=True)
    h[..., 0] = pan_actual(h[..., 0])
    return h


def share_dir():
    from .tasks.robot import data_path
    return data_path("r6day_s0_d1.npz").parent.parent / "hexapush"


def to_robot(xy, pose):
    """xy [..., 2] world -> robot frame (x forward, y left); pose [3] (x, y, yaw)."""
    d = xy - pose[:2]
    c, s = math.cos(pose[2]), math.sin(pose[2])
    return np.stack([c * d[..., 0] + s * d[..., 1], -s * d[..., 0] + c * d[..., 1]], -1)


def in_view(rel, pan, tilt, z0, z1):
    """Object at robot-frame rel [2] spanning heights z0..z1 inside the camera's field of view (no occlusion)."""
    dx, dy = rel[0] - CAM_X, rel[1]
    r = math.hypot(dx, dy)
    if r < 0.03:
        return False
    bearing = math.degrees(math.atan2(dy, dx)) - pan
    if abs(bearing) > HFOV / 2 + math.degrees(math.atan2(0.04, r)):
        return False
    c = tilt + PITCH
    lo, hi = math.degrees(math.atan2(z0 - CAM_Z, r)), math.degrees(math.atan2(z1 - CAM_Z, r))
    return hi >= c - FOVY / 2 and lo <= c + FOVY / 2


def load_one(f):
    """One episode file -> dict fov, per, head, pos [T,6,2], vis [T,6], act [T], cip [T,4], task [T]."""
    d = np.load(f, allow_pickle=False)
    if "hexapush_even" in str(f) and "fovea_u48" not in d.files:      # not merged yet: fovea_rgb would hold the even fovea
        raise SystemExit(f"{f}: only one fovea layout, run hexa_even_merge first")
    T = len(d["action_id"])
    goals = d["gt_goals_xy"]
    pos = np.zeros((T, N_OBJ, 2), np.float32)
    vis = np.zeros((T, N_OBJ), bool)
    lying = d["gt_can_lying"] if "gt_can_lying" in d.files else np.zeros((T, 4), bool)      # 7.5 cm high instead of 11
    for t in range(T):
        pose = d["gt_robot_xy_yaw"][t]
        pan, tilt = d["gt_head_pan_tilt_deg"][t]
        pos[t, :4] = to_robot(d["gt_cans_xy"][t], pose)
        pos[t, 4:] = to_robot(goals, pose)
        for k in range(N_OBJ):
            z0, z1 = (0.0, 0.075 if lying[t, k] else 0.11) if k < 4 else (0.0, 0.15)
            vis[t, k] = in_view(pos[t, k], pan, tilt, z0, z1)
    return {"fov": d[FOV_KEY], "per": d["periph_rgb"],
            "head": np.stack([d["head_pan_deg"], d["head_tilt_deg"]], -1).astype(np.float32), "pos": pos, "vis": vis,
            "act": d["action_id"].astype(np.int64), "cip": d["gt_can_in_pusher"].astype(bool),
            "task": d["task_id"].astype(np.int64)}


def load(folder, limit=None):
    """-> dict fov [N,3,48,48] u8, per [N,3,16,16] u8, head [N,2] f32, pos [N,6,2] f32, vis [N,6] bool, ep [N] int,
    act [N] executed action (0 on the last frame), cip [N,4] can in pusher (gt), task [N] (S2b-2)."""
    folders = [folder] if isinstance(folder, Path) else [Path(f) for f in str(folder).split(",")]
    files = []
    for fo in folders:                                   # several folders: episodes of each, in order (last = test)
        files += sorted(f for f in glob.glob(str(fo / "*.npz")) if not f.endswith(".tmp.npz"))[:limit]
    n = []
    for f in files:                                       # lengths first: the arrays are filled in place, so the pictures
        with np.load(f, allow_pickle=False) as z:         # never lie in memory twice (26000 episodes: 11 GB)
            n.append(len(z["action_id"]))
    at, out = np.concatenate([[0], np.cumsum(n)]).astype(int), {}
    for e, f in enumerate(files):
        d = load_one(f)
        d["ep"] = np.full(n[e], e)
        for k, v in d.items():
            if k not in out:
                out[k] = np.empty((at[-1], *v.shape[1:]), v.dtype)
            out[k][at[e]:at[e + 1]] = v
    return out


class Encoder(nn.Module):
    """Fovea CNN + periphery CNN + head angles -> 128-d latent; heads: positions [6,2] and visibility logits [6]."""

    def __init__(self):
        super().__init__()
        c = lambda i, o: nn.Sequential(nn.Conv2d(i, o, 3, 2, 1), nn.GELU())
        self.fov = nn.Sequential(c(3, 32), c(32, 64), c(64, 96), c(96, 128), nn.Flatten())          # 48->3: 1152
        self.per = nn.Sequential(nn.Conv2d(3, 32, 3, 1, 1), nn.GELU(), c(32, 64), c(64, 96), nn.Flatten())  # 16->4: 1536
        self.body = nn.Sequential(nn.Linear(1152 + 1536 + 2, 512), nn.GELU(), nn.Linear(512, LAT), nn.Tanh())
        self.pos = nn.Linear(LAT, N_OBJ * 2)
        self.vis = nn.Linear(LAT, N_OBJ)
        self.register_buffer("cam", torch.zeros(1))       # 1 = camera-frame encoder (v18), travels with state_dict

    def load_state_dict(self, sd, strict=True):
        sd = dict(sd)
        sd.setdefault("cam", torch.zeros(1))              # encoders before v18: robot frame
        return super().load_state_dict(sd, strict)

    @property
    def cam_frame(self):
        return bool(self.cam.item() > 0.5)

    def head_in(self, head):
        """Head angles as the net sees them: camera-frame encoders get no pan."""
        if not self.cam_frame:
            return head
        return torch.stack([torch.zeros_like(head[:, 0]), head[:, 1]], -1)

    def pos_out(self, h, head):
        """Position head -> robot frame [n,6,2]; camera-frame encoders rotate by the actual pan head[:, 0] (deg)."""
        p = self.pos(h).view(-1, N_OBJ, 2)
        if not self.cam_frame:
            return p
        a = torch.deg2rad(head[:, 0])[:, None]
        c, s = torch.cos(a), torch.sin(a)
        return torch.stack([c * p[..., 0] - s * p[..., 1], s * p[..., 0] + c * p[..., 1]], -1)

    def latent(self, fov, per, head):
        return self.feats(fov, per, head)[0]

    def feats(self, fov, per, head):
        """-> latent h [n,128] and the flat fovea / periphery CNN features (still spatial: 128x3x3, 96x4x4)."""
        f = self.fov(fov.float() / 255.0)
        p = self.per(per.float() / 255.0)
        return self.body(torch.cat([f, p, self.head_in(head) / 60.0], -1)), f, p

    def forward(self, fov, per, head):
        h = self.latent(fov, per, head)
        return h, self.pos_out(h, head), self.vis(h)


# Range head (v16, ProveNet / user 2026-12-11): live, the position head squeezes far distances (cans at 1.0 m read as
# 0.59 m, goals saturate at ~0.97 m) and there is no colour-free can output. A separate head Rg (kept apart in the
# checkpoint like the pusher head, so code_v0 and old readers stay unchanged) on the latent AND the spatial CNN
# features says, per object k: (a) the distance robot centre -> object as a distribution over NDB log-spaced bins
# (soft cross-entropy; read out as the expected log distance), (b) the elevation of the object's foot point relative to
# the optical axis (deg) -> distance by the camera geometry (sim_s1_v6 / user tape: lens 0.045 m ahead, 0.14 m high,
# mount pitch -7.5 deg); and colour-free: for NAB bearing bins across the view, whether a game can (any colour) stands
# there and its distance (same bins). Distances are from the robot centre as in pos / code_v0.
NDB = 20
DB_LO, DB_HI = math.log(0.08), math.log(2.0)
DB_C = np.linspace(DB_LO, DB_HI, NDB).astype(np.float32)      # bin centres (log m)
DB_SIG = float(DB_C[1] - DB_C[0])
NAB, AB_HALF = 12, 36.0                                        # bearing bins of 6 deg over -36..36 deg (camera)
AB_C = np.linspace(-AB_HALF + AB_HALF / NAB, AB_HALF - AB_HALF / NAB, NAB).astype(np.float32)
GEO_X, GEO_Z, GEO_PITCH = 0.045, 0.14, -7.5


class RangeHead(nn.Module):
    def __init__(self):
        super().__init__()
        self.f = nn.Sequential(nn.Linear(LAT + 1152 + 1536 + 2, 384), nn.GELU())
        self.od = nn.Linear(384, N_OBJ * NDB)
        self.oe = nn.Linear(384, N_OBJ)
        self.ao = nn.Linear(384, NAB)
        self.ad = nn.Linear(384, NAB * NDB)

    def forward(self, h, f, p, head):
        z = self.f(torch.cat([h, f, p, head / 60.0], -1))
        n = z.shape[0]
        return {"od": self.od(z).view(n, N_OBJ, NDB), "oe": self.oe(z), "ao": self.ao(z),
                "ad": self.ad(z).view(n, NAB, NDB)}


def cam_rel(pos, pan):
    """Robot-frame pos [...,2] -> distance from the lens and bearing relative to the camera axis (deg)."""
    dx, dy = pos[..., 0] - GEO_X, pos[..., 1]
    return np.hypot(dx, dy), np.degrees(np.arctan2(dy, dx)) - pan


def rng_labels(pos, vis, m, head):
    """Numpy labels for the range head: dist [n,6], foot elevation [n,6], any-can occupancy [n,NAB] (+ valid [n]),
    any-can distance [n,NAB]."""
    pan, tilt = head[:, 0:1], head[:, 1:2]
    r = np.linalg.norm(pos, axis=-1)
    rc, b = cam_rel(pos, pan)
    elev = np.degrees(np.arctan2(-GEO_Z, np.maximum(rc, 0.03))) - (tilt + GEO_PITCH)
    can_in = vis[:, :4] & m[:, :4]
    k = np.clip(((b[:, :4] + AB_HALF) / (2 * AB_HALF / NAB)).astype(int), 0, NAB - 1)
    inside = np.abs(b[:, :4]) < AB_HALF
    occ = np.zeros((len(pos), NAB), bool)
    ad = np.full((len(pos), NAB), 9.0, np.float32)
    for c in range(4):
        sel = can_in[:, c] & inside[:, c]
        rows = np.flatnonzero(sel)
        occ[rows, k[rows, c]] = True
        ad[rows, k[rows, c]] = np.minimum(ad[rows, k[rows, c]], r[rows, c])
    return {"r": r.astype(np.float32), "e": elev.astype(np.float32), "occ": occ, "occ_ok": m[:, :4].all(-1), "ad": ad}


def soft_ce(logits, r):
    """Soft cross-entropy of distance logits [...,NDB] against true distances r [...] (Gaussian over log bins)."""
    t = torch.exp(-0.5 * ((torch.from_numpy(DB_C) - torch.log(r.clamp(0.05, 3.0))[..., None]) / DB_SIG) ** 2)
    t = t / t.sum(-1, keepdim=True)
    return -(t * torch.log_softmax(logits, -1)).sum(-1)


def rng_loss(out, L, V, M):
    """Range head loss on one batch: labels L (rng_labels), in view V [n,6] and trusted M [n,6] (float tensors)."""
    w = V * M
    r, e = torch.from_numpy(L["r"]), torch.from_numpy(L["e"])
    lo = (soft_ce(out["od"], r) * w).sum() / w.sum().clamp(min=1)
    lo = lo + (nn.functional.smooth_l1_loss(out["oe"], e, reduction="none", beta=0.5) * w).sum() / w.sum().clamp(min=1) / 2
    ok = torch.from_numpy(L["occ_ok"]).float()[:, None]
    occ = torch.from_numpy(L["occ"]).float()
    lo = lo + (nn.functional.binary_cross_entropy_with_logits(out["ao"], occ, reduction="none") * ok).sum() / (ok.sum() * NAB).clamp(min=1)
    wo = occ * ok
    lo = lo + (soft_ce(out["ad"], torch.from_numpy(L["ad"]).clamp(max=3.0)) * wo).sum() / wo.sum().clamp(min=1)
    return lo


def rng_decode(out, head):
    """Range head outputs -> numpy: dist_cls [n,6], dist_geo [n,6] (lens distance + GEO_X, as from the robot centre
    along the view), any_p [n,NAB], any_d [n,NAB]."""
    c = torch.from_numpy(DB_C)
    dist_cls = torch.exp((torch.softmax(out["od"], -1) * c).sum(-1)).numpy()
    foot = out["oe"].numpy() + head[:, 1:2] + GEO_PITCH
    rc = GEO_Z / np.tan(np.radians(np.clip(-foot, 3.5, 80.0)))         # foot >= 3.5 deg below horizontal (<= 2.3 m)
    any_d = torch.exp((torch.softmax(out["ad"], -1) * c).sum(-1)).numpy()
    return {"dist_cls": dist_cls, "dist_geo": (rc + GEO_X).astype(np.float32),
            "any_p": torch.sigmoid(out["ao"]).numpy(), "any_d": any_d}


def batch(D, idx):
    return (torch.from_numpy(D["fov"][idx]), torch.from_numpy(D["per"][idx]), torch.from_numpy(D["head"][idx]))


FOV_KEY = "fovea_rgb"   # --fov-key fovea_u48 (2026-12-27): the evenly spread fovea of netresearch/hexa_gen_even.py
AUG_STRONG = False      # --aug-strong (2026-12-23): illumination-independent colours, see augment


def augment(fov, per, g):
    """Photometric augmentation, the same for fovea and periphery of one frame: brightness x0.6-1.4, per-channel gain
    +-12 %, additive offset +-15 grey levels, pixel noise std 4 (so light and colour cast cannot serve as a scene key).
    AUG_STRONG (2026-12-23, user: colour recognition should not depend on the lighting; live frames are green-tinted by
    the camera's white balance, the yellow can in the pusher looks pale yellow-green): on top, per frame an illuminant /
    white-balance error - warm/cool tint t (R x (1+t), B x (1-t), t +-0.25), green/magenta tint u (G x (1+u), u +-0.15)
    - a saturation factor 0.55-1.25 around the pixel's grey value and a gamma 0.8-1.25."""
    n = fov.shape[0]
    gain = g.uniform(0.6, 1.4, (n, 1, 1, 1)) * g.uniform(0.88, 1.12, (n, 3, 1, 1))
    if AUG_STRONG:
        t, u = g.uniform(-0.25, 0.25, n), g.uniform(-0.15, 0.15, n)
        gain = gain * np.stack([1 + t, 1 + u, 1 - t], 1)[:, :, None, None]
    gain = torch.from_numpy(gain.astype(np.float32))
    off = torch.from_numpy(g.uniform(-15, 15, (n, 1, 1, 1)).astype(np.float32))
    f = fov.float() * gain + off + 4 * torch.randn(fov.shape)
    p = per.float() * gain + off + 4 * torch.randn(per.shape)
    if AUG_STRONG:
        sat = torch.from_numpy(g.uniform(0.55, 1.25, (n, 1, 1, 1)).astype(np.float32))
        gam = torch.from_numpy(g.uniform(0.8, 1.25, (n, 1, 1, 1)).astype(np.float32))
        out = []
        for x in (f, p):
            x = x.clamp(0, 255)
            grey = x.mean(1, keepdim=True)
            x = (grey + sat * (x - grey)).clamp(0, 255)
            out.append(255.0 * (x / 255.0) ** gam)
        f, p = out
    return f.clamp(0, 255), p.clamp(0, 255)


def load_real(name, runs):
    """Labelled live frames (scripts/hexa_real_goals.py --export) of the given runs: goal visibility only."""
    p = Path(name) if Path(name).exists() else share_dir() / name
    d = np.load(p)
    m = np.isin(d["run"].astype(str), [str(r) for r in runs])
    R = {"fov": d["fov"][m], "per": d["per"][m], "head": d["head"][m],
         "V": np.stack([d["A"][m], d["B"][m]], -1).astype(np.float32)}
    if "can_idx" in d.files:          # target-can visibility (labels with can_visible; -1 = not labelled)
        R["ci"], R["cv"] = d["can_idx"][m].astype(np.int64), d["can_vis"][m].astype(np.float32)
    return R


def kv(x):
    """'3:4,1:2' -> {3: 4.0, 1: 2.0}; '' -> None."""
    return {int(a.split(":")[0]): float(a.split(":")[1]) for a in x.split(",")} if x else None


def load_overhead(name, runs, rep=None):
    """Live frames with overhead-camera truth (scripts/hexa_overhead_export.py): pos [N,6,2], vis [N,6], mask m [N,6].
    rep {series: factor}: repeat the frames of these series (few standing scans next to thousands of run frames)."""
    p = Path(name) if Path(name).exists() else share_dir() / name
    d = np.load(p)
    sel = [str(r) for r in runs]               # run ids, or whole series names of the v2 export (s1..s4, scan_on, ...)
    k = np.isin(d["run"].astype(str), sel)
    if "series" in d.files:
        k |= np.isin(d["series"].astype(str), sel)
    k = np.flatnonzero(k)
    if rep and "series" in d.files:
        ser = d["series"].astype(str)[k]
        k = np.repeat(k, [rep.get(x, 1) for x in ser])
    O = {x: d[x][k] for x in ("fov", "per", "head", "pos", "vis", "m")}
    O["m"] &= np.isfinite(O["pos"]).all(-1)
    if "edge" in d.files:                    # goal at the side edge of the view: visibility label uncertain, no loss
        O["m"] &= ~d["edge"][k]
    O["pos"] = np.nan_to_num(O["pos"])      # masked anyway, but NaN x 0 = NaN would poison the loss
    # position label trusted: m without the cans known to be off the table (export v11+: visibility "no", no position)
    O["pm"] = O["m"] & d["pm"][k] if "pm" in d.files else O["m"].copy()
    if "cip" in d.files:                     # can k in the pusher (overhead oracle), trusted where cip_m
        O["cip"], O["cip_m"] = d["cip"][k], d["cip_m"][k]
    if "series" in d.files:
        O["series"] = d["series"][k].astype(str)
    return O


def focus_groups(O, near=(0.13, 0.27)):
    """Live frames drawn more often with --ov-focus (PLAN_ENCODER_61.md, arm G), as index groups: can k in view, outside the pusher
    and 13-27 cm from the robot's centre (or on the standing pictures of the series near_goal*, whose place may be unknown), one
    group per colour; goal A / goal B in view with a can in the pusher. A group is drawn first, then a frame of it, so that a
    colour with few pictures comes as often as the others. Empty groups are left out."""
    r = np.hypot(O["pos"][:, :4, 0], O["pos"][:, :4, 1])
    seen = O["vis"] & O["m"]
    still = np.char.startswith(O["series"], "near_goal")
    out = ~(O["cip"] & O["cip_m"])
    G = [np.flatnonzero(seen[:, k] & out[:, k] & ((O["pm"][:, k] & (r[:, k] >= near[0]) & (r[:, k] < near[1])) | still)) for k in range(4)]
    G += [np.flatnonzero(seen[:, g] & (O["cip"] & O["cip_m"]).any(1)) for g in (4, 5)]
    return [g for g in G if len(g)]


def pair_groups(O, near=0.15, alone=0.30, lo=0.13, mid=0.20, hi=0.80):
    """--ov-groups pairs (PLAN_YELLOW.md): can k in view, outside the pusher, 13-80 cm away with another known can closer than 15 cm
    (one group per colour); yellow alone and green alone (no known can within 30 cm, 20-80 cm); goal A / B in view with a can in the pusher."""
    P = O["pos"][:, :4]
    r, seen, out = np.hypot(P[..., 0], P[..., 1]), O["vis"] & O["m"], ~(O["cip"] & O["cip_m"])
    d = np.linalg.norm(P[:, :, None] - P[:, None], axis=-1)
    d = np.where(O["pm"][:, None, :4], d, 9.0)
    d[:, range(4), range(4)] = 9.0
    d, ok = d.min(-1), seen[:, :4] & out & O["pm"][:, :4] & (r < hi)
    G = [np.flatnonzero(ok[:, k] & (r[:, k] >= lo) & (d[:, k] < near)) for k in range(4)]
    G += [np.flatnonzero(ok[:, k] & (r[:, k] >= mid) & (d[:, k] > alone)) for k in (3, 1)]
    G += [np.flatnonzero(seen[:, g] & (O["cip"] & O["cip_m"]).any(1)) for g in (4, 5)]
    return [g for g in G if len(g)]


def load_cip_live(name, before, cols=(1, 3), yw=4.0):
    """Live pusher-head frames (scripts/hexa_cip_ft_data.py) of the episodes with stamp < before. Weight per colour:
    trusted mask cip_m, x yw for the colours in cols on positives (can k in the pusher) and on hard negatives (can k
    trusted, not in the pusher, and either the pixel bit set with the can > 0.22 m away, or the can 0.15-0.40 m ahead).
    focus = rows with a positive of those colours, hard = rows with a hard negative of them (sampled half / half)."""
    p = Path(name) if Path(name).exists() else share_dir() / name
    d = np.load(p)
    k = np.flatnonzero(d["stamp"] < before)
    CL = {x: d[x][k] for x in ("fov", "per", "head", "pos", "cip", "cip_m", "safety", "stamp")}
    w = CL["cip_m"].astype(np.float32)
    posk = np.zeros(len(k), bool)
    hardk = np.zeros(len(k), bool)
    pix = (CL["safety"] >> 2) & 1 == 1
    for c in cols:
        r = np.linalg.norm(CL["pos"][:, c], axis=-1)
        neg = CL["cip_m"][:, c] & ~CL["cip"][:, c]
        hard = neg & ((pix & (r > 0.22)) | ((CL["pos"][:, c, 0] > 0) & (r > 0.15) & (r < 0.40)))
        pk = CL["cip"][:, c] & CL["cip_m"][:, c]
        w[:, c] *= np.where(pk | hard, yw, 1.0)
        posk |= pk
        hardk |= hard
    CL["w"] = w
    CL["focus"], CL["hard"] = np.flatnonzero(posk), np.flatnonzero(hardk & ~posk)
    return CL


def train(D, tr, updates, seed, lr=2e-3, aug=True, R=None, real_n=16, real_w=1.0, real_can=False, O=None, ov_n=16,
          ov_w=1.0, cip_w=0.0, cip_down_w=1.0, rng_w=0.0, init=None, ov_pos_w=None, ov_bear_w=None, cam=False,
          finetune=None, CL=None, cl_n=32, cl_w=1.0, cl_focus=0.5, ov_focus=0.0, ov_groups="near"):
    """R: real labelled frames; each update adds real_n of them, loss = real_w x BCE on the goal visibilities (4, 5)
    only (no positions are known). Hard negatives: real objects the encoder took for a goal.
    O: live frames with overhead truth; each update adds ov_n of them with the simulation's position and visibility
    loss, restricted to the objects with a trusted label (mask m), weight ov_w.
    ov_focus: share of these ov_n frames that comes from focus_groups(O) instead of from all of them.
    cip_w > 0 (v13): a separate head C on the latent says "can k in the pusher" (4 logits); BCE on the simulation's
    gt_can_in_pusher (weight cip_w) and on the overhead oracle's (cip, trusted where cip_m; weight ov_w x cip_w, live
    frames with the head down (tilt < -5) x cip_down_w).
    rng_w > 0 (v16): the range head Rg (see RangeHead) on sim frames and on the overhead frames (trusted objects only).
    init (v16d): tag of a trained encoder; it is loaded and FROZEN (with its pusher head), only the range head learns
    (the colour / position heads stay exactly as in that encoder).
    finetune (2026-12-22): tag of a trained encoder; encoder, pusher head and range head start from it and ALL of them
    keep learning (lr as given, one-cycle) on the same losses as above.
    CL (2026-12-22, yellow in the pusher): live frames with overhead truth (load_cip_live) for the pusher head only;
    each update adds cl_n of them, a share cl_focus drawn from the focus rows (positives / hard negatives of the
    weighted colours, half of them positives, half hard negatives), BCE x CL["w"] (trusted mask x colour weight), weight cl_w.
    Returns E, or (E, C) with the pusher head, or (E, C, Rg) with the range head (C may be None)."""
    torch.manual_seed(seed)
    E = Encoder()
    if cam:                                  # v18: camera frame (head pan of the frames = ACTUAL pan, see run)
        E.cam.fill_(1.0)
    C = nn.Linear(LAT, 4) if cip_w > 0 else None
    Rg = RangeHead() if rng_w > 0 else None
    if finetune:
        ck = torch.load(enc_path(finetune, 0), map_location="cpu")
        E.load_state_dict(ck["state_dict"])
        if C is not None and "cip_head" in ck:
            C.load_state_dict(ck["cip_head"])
        if Rg is not None and "rng_head" in ck:
            Rg.load_state_dict(ck["rng_head"])
    if init:
        ck = torch.load(enc_path(init, 0), map_location="cpu")
        E.load_state_dict(ck["state_dict"])
        C = None
        if "cip_head" in ck:
            C = nn.Linear(LAT, 4)
            C.load_state_dict(ck["cip_head"])
        for q in list(E.parameters()) + (list(C.parameters()) if C is not None else []):
            q.requires_grad_(False)
        R, cip_w = None, 0.0                 # frozen: only the range losses matter
    fwd = lambda a, b, c: (lambda h, f, p: (h, E.pos_out(h, c), E.vis(h), (f, p)))(*E.feats(a, b, c))
    params = [] if init else list(E.parameters()) + (list(C.parameters()) if C is not None else [])
    params += list(Rg.parameters()) if Rg is not None else []
    opt = torch.optim.AdamW(params, lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=updates)
    g = np.random.default_rng(seed)
    FG, nfo = ((pair_groups if ov_groups == "pairs" else focus_groups)(O), int(round(ov_n * ov_focus))) if O is not None and ov_focus > 0 else ([], 0)
    if nfo:
        print("focus groups", [len(x) for x in FG], "frames per update", nfo, "of", ov_n, flush=True)
    for k in range(updates):
        if k and k % 5000 == 0:
            print("seed", seed, "step", k, flush=True)
        i = tr[g.integers(0, len(tr), 128)]
        fov, per, head = batch(D, i)
        if aug:
            fov, per = augment(fov, per, g)
        h, pos, vl, fp = fwd(fov, per, head)
        P, V = torch.from_numpy(D["pos"][i]), torch.from_numpy(D["vis"][i]).float()
        err = nn.functional.smooth_l1_loss(pos, P.clamp(-1.6, 1.6), reduction="none", beta=0.05).sum(-1)
        loss = (err * (0.1 + V)).mean() + nn.functional.binary_cross_entropy_with_logits(vl, V)
        if Rg is not None:
            ones = np.ones((len(i), N_OBJ), bool)
            L = rng_labels(D["pos"][i], D["vis"][i], ones, D["head"][i])
            loss = loss + rng_w * rng_loss(Rg(h, *fp, E.head_in(head)), L, V, torch.ones_like(V))
        if C is not None and cip_w > 0:
            loss = loss + cip_w * nn.functional.binary_cross_entropy_with_logits(C(h), torch.from_numpy(D["cip"][i]).float())
        if R is not None:
            j = g.integers(0, len(R["V"]), real_n)
            rf, rp = torch.from_numpy(R["fov"][j]), torch.from_numpy(R["per"][j])
            if aug:
                rf, rp = augment(rf, rp, g)
            _, _, rv = E(rf, rp, torch.from_numpy(R["head"][j]))
            loss = loss + real_w * nn.functional.binary_cross_entropy_with_logits(rv[:, 4:6], torch.from_numpy(R["V"][j]))
            if real_can and "ci" in R:
                ci = torch.from_numpy(R["ci"][j])
                km = ci >= 0
                if km.any():
                    lc = rv[km].gather(1, ci[km, None])[:, 0]
                    loss = loss + real_w * nn.functional.binary_cross_entropy_with_logits(lc, torch.from_numpy(R["cv"][j])[km])
        if O is not None:
            j = g.integers(0, len(O["m"]), ov_n - nfo)
            if nfo:
                j = np.concatenate([j, [g.choice(FG[q]) for q in g.integers(0, len(FG), nfo)]])
            of, op = torch.from_numpy(O["fov"][j]), torch.from_numpy(O["per"][j])
            if aug:
                of, op = augment(of, op, g)
            ohd = torch.from_numpy(O["head"][j])
            oh, opos, ov, ofp = fwd(of, op, ohd)
            OP, OV, OM = (torch.from_numpy(O[x][j]) for x in ("pos", "vis", "m"))
            OV, OM = OV.float(), OM.float()
            oe = nn.functional.smooth_l1_loss(opos, OP.clamp(-1.6, 1.6), reduction="none", beta=0.05).sum(-1)
            ob = nn.functional.binary_cross_entropy_with_logits(ov, OV, reduction="none")
            PM = torch.from_numpy(O["pm"][j]).float()
            if ov_pos_w:                    # v17x: per-object weight of the position loss on overhead frames
                oe = oe * torch.tensor([ov_pos_w.get(q, 1.0) for q in range(N_OBJ)])
            loss = loss + ov_w * ((oe * (0.1 + OV) * PM).sum() + (ob * OM).sum()) / OM.sum().clamp(min=1)
            if ov_bear_w:                   # v17y: bearing (from the camera) error of object k where in view, r > 0.1 m
                rel = OP.clamp(-1.6, 1.6)
                bt = torch.atan2(rel[..., 1], rel[..., 0] - CAM_X)
                bp = torch.atan2(opos[..., 1], opos[..., 0] - CAM_X)
                db = torch.atan2(torch.sin(bp - bt), torch.cos(bp - bt))
                BM = OV * PM * (rel.norm(dim=-1) > 0.1).float()
                bw = torch.tensor([ov_bear_w.get(q, 0.0) for q in range(N_OBJ)])
                be = nn.functional.smooth_l1_loss(db, torch.zeros_like(db), reduction="none", beta=0.05) * bw * BM
                loss = loss + ov_w * be.sum() / OM.sum().clamp(min=1)
            if Rg is not None:
                L = rng_labels(O["pos"][j], O["vis"][j], O["m"][j], O["head"][j])
                loss = loss + ov_w * rng_w * rng_loss(Rg(oh, *ofp, E.head_in(ohd)), L, OV, OM)
            if C is not None and cip_w > 0 and "cip" in O:
                CM = torch.from_numpy(O["cip_m"][j]).float()
                CM = CM * torch.from_numpy(np.where(O["head"][j, 1] < -5, cip_down_w, 1.0).astype(np.float32))[:, None]
                cb = nn.functional.binary_cross_entropy_with_logits(C(oh), torch.from_numpy(O["cip"][j]).float(), reduction="none")
                loss = loss + ov_w * cip_w * (cb * CM).sum() / CM.sum().clamp(min=1)
        if CL is not None and C is not None and cl_n > 0:
            nf = int(round(cl_n * cl_focus / 2))
            j = np.concatenate([CL["focus"][g.integers(0, len(CL["focus"]), nf)], CL["hard"][g.integers(0, len(CL["hard"]), nf)],
                                g.integers(0, len(CL["w"]), cl_n - 2 * nf)])
            cf, cp = torch.from_numpy(CL["fov"][j]), torch.from_numpy(CL["per"][j])
            if aug:
                cf, cp = augment(cf, cp, g)
            ch = E.latent(cf, cp, torch.from_numpy(CL["head"][j]))
            CW = torch.from_numpy(CL["w"][j])
            cb = nn.functional.binary_cross_entropy_with_logits(C(ch), torch.from_numpy(CL["cip"][j]).float(), reduction="none")
            loss = loss + cl_w * (cb * CW).sum() / CW.sum().clamp(min=1)
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
        if (k + 1) % 2000 == 0:
            print("update", k + 1, "loss", round(loss.item(), 4), flush=True)
    if Rg is not None:
        return E.eval(), (C.eval() if C is not None else None), Rg.eval()
    return E.eval() if C is None else (E.eval(), C.eval())


@torch.no_grad()
def predict(E, D, idx):
    pos, vis = [], []
    for j in range(0, len(idx), 2048):
        _, p, v = E(*batch(D, idx[j:j + 2048]))
        pos.append(p.numpy())
        vis.append(v.numpy() > 0)
    return np.concatenate(pos), np.concatenate(vis)


def check(E, D, te):
    pos, vis = predict(E, D, te)
    P, V = D["pos"][te], D["vis"][te]
    err = np.linalg.norm(pos - P, axis=-1)
    dist = np.linalg.norm(P, axis=-1)
    out = {"vis_acc": round(float((vis == V).mean()), 4), "n_test": int(len(te))}
    for name, sl in (("cans", slice(0, 4)), ("goals", slice(4, 6))):
        e, v, r = err[:, sl][V[:, sl]], V[:, sl], dist[:, sl][V[:, sl]]
        out[name] = {"median_cm": round(float(np.median(e)) * 100, 1), "within5": round(float((e < 0.05).mean()), 3),
                     "within10": round(float((e < 0.10).mean()), 3), "n": int(v.sum()),
                     "vis_recall": round(float(vis[:, sl][v].mean()), 3)}
        for lo, hi in ((0, 0.3), (0.3, 0.6), (0.6, 1.0), (1.0, 2.0)):
            m = (r >= lo) & (r < hi)
            if m.any():
                out[name][f"median_cm_{lo}-{hi}m"] = round(float(np.median(e[m])) * 100, 1)
    return out


CIP_THR = 0.5                              # recommended threshold on sigmoid(C(h)) for "can in the pusher"


@torch.no_grad()
def check_cip(E, C, D, te):
    """Sim held-out frames: recall / false-alarm rate of the pusher head at CIP_THR, head up and head down."""
    p = []
    for j in range(0, len(te), 2048):
        h, _, _ = E(*batch(D, te[j:j + 2048]))
        p.append(torch.sigmoid(C(h)).numpy())
    p, y = np.concatenate(p) >= CIP_THR, D["cip"][te]
    down = (D["head"][te, 1] < -5)[:, None] & np.ones_like(y)
    out = {}
    for name, sel in (("all", np.ones_like(y)), ("down", down)):
        pos, neg = y & sel, ~y & sel
        out[name] = {"rec": round(float(p[pos].mean()), 3) if pos.any() else None, "n_pos": int(pos.sum()),
                     "fa": round(float(p[neg].mean()), 4) if neg.any() else None}
    return out


@torch.no_grad()
def rng_predict(E, Rg, fov, per, head, bs=1024):
    """Numpy frames -> pos [n,6,2], vis probabilities [n,6] and the decoded range head outputs (rng_decode)."""
    P, V, out = [], [], []
    for j in range(0, len(fov), bs):
        hd = torch.from_numpy(np.ascontiguousarray(head[j:j + bs]))
        h, f, p = E.feats(torch.from_numpy(np.ascontiguousarray(fov[j:j + bs])),
                          torch.from_numpy(np.ascontiguousarray(per[j:j + bs])), hd)
        P.append(E.pos_out(h, hd).numpy())
        V.append(torch.sigmoid(E.vis(h)).numpy())
        out.append(rng_decode(Rg(h, f, p, E.head_in(hd)), hd.numpy()))
    return np.concatenate(P), np.concatenate(V), {k: np.concatenate([o[k] for o in out]) for k in out[0]}


def range_table(P, R, L, V, M):
    """Distance check: for objects in view and trusted, median / p10 / p90 of each distance read-out per GT bin and the
    median absolute error; any-can bins: recall and false-alarm rate, distance error on hits."""
    gt = L["r"]
    w = V & M
    out = {}
    reads = {"pos": np.linalg.norm(P, axis=-1), "cls": R["dist_cls"], "geo": R["dist_geo"]}
    for name, sl in (("cans", slice(0, 4)), ("goals", slice(4, 6))):
        g = gt[:, sl][w[:, sl]]
        o = {"n": int(len(g))}
        for rd, x in reads.items():
            x = x[:, sl][w[:, sl]]
            o[f"mae_{rd}"] = round(float(np.median(np.abs(x - g))), 3) if len(g) else None
            for lo, hi in ((0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0), (1.0, 1.3)):
                mm = (g >= lo) & (g < hi)
                if mm.sum() >= 5:
                    o[f"{rd}_{lo}-{hi}"] = [round(float(q), 2) for q in np.percentile(x[mm], [10, 50, 90])] + [int(mm.sum())]
        out[name] = o
    ok = L["occ_ok"]
    occ, pa = L["occ"][ok], R["any_p"][ok] > 0.5
    hit = occ & pa
    out["any"] = {"rec": round(float(pa[occ].mean()), 3) if occ.any() else None,
                  "fa": round(float(pa[~occ].mean()), 4) if (~occ).any() else None, "n_pos": int(occ.sum()),
                  "mae_d": round(float(np.median(np.abs(R["any_d"][ok][hit] - L["ad"][ok][hit]))), 3) if hit.any() else None}
    for lo, hi in ((0.2, 0.6), (0.6, 1.0), (1.0, 1.6)):
        mm = occ & (L["ad"][ok] >= lo) & (L["ad"][ok] < hi)
        if mm.any():
            out["any"][f"rec_{lo}-{hi}"] = round(float(pa[mm].mean()), 3)
    return out


@torch.no_grad()
def check_bear(E, D, te):
    """Sim held-out frames, bearing and distance from the lens by zone (hexa_res.score, own threshold), head straight and
    turned (over 7.5 deg)."""
    from . import hexa_res as R
    te = te[::2]
    pos, vis = [], []
    for j in range(0, len(te), 2048):
        _, p, v = E(*batch(D, te[j:j + 2048]))
        pos.append(p.numpy())
        vis.append(v.numpy())
    pos, vis, head = np.concatenate(pos), np.concatenate(vis), D["head"][te]
    b, r, v = R.labels(D["pos"][te], head)
    pb, pr, _ = R.labels(pos, head)
    pb = pb.clip(-HFOV / 2, HFOV / 2)                     # reported outside the picture = at its edge
    out = {}
    for name, k in (("straight", np.abs(head[:, 0]) <= 7.5), ("turned", np.abs(head[:, 0]) > 7.5)):
        if k.sum() > 100:
            out[name] = R.score({"b": b[k], "r": r[k], "v": v[k]}, {"b": pb[k], "r": pr[k], "p": vis[k]}, None, r[k] > 0.13)
    return out


def check_rng(E, Rg, D, te):
    """Sim held-out frames (every 4th): range_table."""
    te = te[::4]
    P, _, R = rng_predict(E, Rg, D["fov"][te], D["per"][te], D["head"][te])
    L = rng_labels(D["pos"][te], D["vis"][te], np.ones((len(te), N_OBJ), bool), D["head"][te])
    return range_table(P, R, L, D["vis"][te], np.ones((len(te), N_OBJ), bool))


def enc_path(tag, seed):
    return share_dir() / f"hexa_percept_{tag}_s{seed}.pt"


def run(a):
    global AUG_STRONG, FOV_KEY
    AUG_STRONG, FOV_KEY = a.aug_strong, a.fov_key
    torch.set_num_threads(a.threads)
    D = load(",".join(str(ROOT / x[5:] if x.startswith("repo/") else share_dir() / x) for x in a.data.split(",")), a.limit)
    eps = D["ep"]
    if a.need_episodes and int(eps.max()) + 1 != a.need_episodes:
        raise SystemExit(f"{int(eps.max()) + 1} episodes found, {a.need_episodes} wanted")
    cut = int(eps.max()) + 1 - a.test_episodes if a.test_episodes else int(np.ceil(eps.max() * 0.9))
    tr, te = np.flatnonzero(eps < cut), np.flatnonzero(eps >= cut)
    print("frames", len(eps), "train", len(tr), "test", len(te), flush=True)
    R = None
    if a.real:
        R = load_real(a.real, a.real_runs.split(","))
        print("real frames", len(R["V"]), "A", int(R["V"][:, 0].sum()), "B", int(R["V"][:, 1].sum()), flush=True)
        if a.cam_frame:
            R["head"] = live_head(R["head"])
    O = None
    if a.overhead:
        rep = {x.split(":")[0]: int(x.split(":")[1]) for x in a.ov_rep.split(",")} if a.ov_rep else None
        O = load_overhead(a.overhead, a.ov_runs.split(","), rep)
        print("overhead frames", len(O["m"]), "labelled in view", (O["vis"] & O["m"]).sum(0).tolist(), flush=True)
        if a.cam_frame:                      # live frames: commanded -> actual pan (sim frames: the sim head turns 1:1)
            O["head"] = live_head(O["head"])
    CL = None
    if a.cip_live:
        CL = load_cip_live(a.cip_live, a.cip_live_before, tuple(int(x) for x in a.cip_live_cols.split(",")), a.cip_live_yw)
        print("cip-live frames", len(CL["w"]), "episodes", len(np.unique(CL["stamp"])), "focus", len(CL["focus"]), "hard", len(CL["hard"]),
              "positives", CL["cip"].sum(0).tolist(), flush=True)
        if a.cam_frame:
            CL["head"] = live_head(CL["head"])
    E = train(D, tr, a.updates, a.seed, lr=a.lr, aug=not a.no_aug, R=R, real_n=a.real_n, real_w=a.real_w, real_can=a.real_can,
              O=O, ov_n=a.ov_n, ov_w=a.ov_w, cip_w=a.cip_w, cip_down_w=a.cip_down_w, rng_w=a.rng_w, init=a.init,
              ov_pos_w=kv(a.ov_pos_w), ov_bear_w=kv(a.ov_bear_w), cam=a.cam_frame,
              finetune=a.finetune, CL=CL, cl_n=a.cip_live_n, cl_w=a.cip_live_w, cl_focus=a.cip_live_focus, ov_focus=a.ov_focus, ov_groups=a.ov_groups)
    E, C, Rg = (E + (None,) if len(E) == 2 else E) if isinstance(E, tuple) else (E, None, None)
    tr_eps = np.flatnonzero(eps < max(1, cut // 10))                       # first 10 % of the training episodes
    row = {"tag": a.tag, "data": a.data, "updates": a.updates, "seed": a.seed, "aug": not a.no_aug,
           "real": a.real, "real_runs": a.real_runs, "real_n": a.real_n, "real_w": a.real_w, "real_can": a.real_can,
           "overhead": a.overhead, "ov_runs": a.ov_runs, "ov_n": a.ov_n, "ov_w": a.ov_w, "ov_rep": a.ov_rep, "ov_focus": a.ov_focus, "ov_groups": a.ov_groups, "cip_w": a.cip_w, "cip_down_w": a.cip_down_w, "rng_w": a.rng_w, "init": a.init, "ov_pos_w": a.ov_pos_w, "ov_bear_w": a.ov_bear_w, "cam_frame": a.cam_frame, "lr": a.lr, "aug_strong": a.aug_strong, "finetune": a.finetune, "cip_live": a.cip_live,
           "cip_live_before": a.cip_live_before, "cip_live_n": a.cip_live_n, "cip_live_w": a.cip_live_w,
           "cip_live_yw": a.cip_live_yw, "cip_live_cols": a.cip_live_cols, "cip_live_focus": a.cip_live_focus, "n_episodes": int(eps.max() + 1), "fov_key": a.fov_key, "check": check(E, D, te), "check_train": check(E, D, tr_eps)}
    p = enc_path(a.tag, a.seed)
    if C is not None:
        row["check_cip"] = check_cip(E, C, D, te)
    ck = {"state_dict": E.state_dict(), "check": row["check"], "data": a.data, "fov_key": a.fov_key}
    if a.cam_frame:
        row["check_bear"] = check_bear(E, D, te)
    if a.cam_frame:
        ck["frame"], ck["pan_map"] = "camera", {"cmd": PAN_CMD.tolist(), "act": PAN_ACT.tolist(), "gain_out": PAN_GAIN_OUT}
    if C is not None:                        # kept apart: readers without the head load state_dict unchanged
        ck["cip_head"], ck["cip_thr"] = C.state_dict(), CIP_THR
    if Rg is not None:
        row["check_rng"] = check_rng(E, Rg, D, te)
        ck["rng_head"] = Rg.state_dict()
    torch.save(ck, p)
    row["encoder"] = str(p)
    print(json.dumps(row), flush=True)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


@torch.no_grad()
def real(a):
    """The 7 real calibration frames: predicted position / visibility of can 0 (red) and of both goals."""
    E = Encoder()
    E.load_state_dict(torch.load(enc_path(a.tag, a.seed), map_location="cpu")["state_dict"])
    E.eval()
    d = np.load(a.calib, allow_pickle=False)
    truth = {"can_in_pusher": 0.13, "can_20cm": 0.285, "can_40cm": 0.485, "can_60cm": 0.685}
    head = np.stack([d["head_pan_deg"], d["head_tilt_deg"]], -1).astype(np.float32)
    _, pos, vl = E(torch.from_numpy(d["fovea_rgb"]), torch.from_numpy(d["periph_rgb"]), torch.from_numpy(head))
    rows = []
    for k, lab in enumerate(d["labels"]):
        r = {"label": str(lab), "can0_xy": [round(float(x), 3) for x in pos[k, 0]],
             "can0_vis": round(float(torch.sigmoid(vl[k, 0])), 3),
             "vis": [round(float(x), 2) for x in torch.sigmoid(vl[k])]}
        if str(lab) in truth:
            r["can0_true_x"] = truth[str(lab)]
            r["err_cm"] = round(float(np.hypot(pos[k, 0, 0] - truth[str(lab)], pos[k, 0, 1])) * 100, 1)
        rows.append(r)
        print(json.dumps(r), flush=True)
    return rows


def parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "real"])
    ap.add_argument("--data", default="s1_babble_v3")
    ap.add_argument("--updates", type=int, default=30000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--tag", default="b300")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--no-aug", action="store_true")
    ap.add_argument("--fov-key", default="fovea_rgb", choices=["fovea_rgb", "fovea_u48"], help="fovea of the episodes; "
                    "live exports always carry theirs under fov. --data repo/...: folder in this checkout, not on the share")
    ap.add_argument("--need-episodes", type=int, default=0, help="stop unless exactly this many episodes were found")
    ap.add_argument("--test-episodes", type=int, default=0, help="hold out exactly the last n episodes; 0: the last 10 %%")
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--calib", default=r"C:\Users\thomas\Projekte\HexaPush\data\calib\calib_raw_640x480_1796281604.npz")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--real", default=None, help="labelled live frames npz (share name or path), goal visibility only")
    ap.add_argument("--real-runs", default="", help="comma list: which runs of --real to train on (rest = test)")
    ap.add_argument("--real-n", type=int, default=16, help="real frames per update (next to 128 sim frames)")
    ap.add_argument("--real-w", type=float, default=1.0)
    ap.add_argument("--real-can", action="store_true", help="also train the target-can visibility on labelled frames")
    ap.add_argument("--overhead", default=None, help="live frames with overhead truth (npz, share name or path)")
    ap.add_argument("--ov-runs", default="", help="comma list: which runs of --overhead to train on")
    ap.add_argument("--ov-n", type=int, default=16)
    ap.add_argument("--ov-w", type=float, default=1.0)
    ap.add_argument("--ov-focus", type=float, default=0.0, help="share of the overhead frames per update from focus_groups")
    ap.add_argument("--ov-groups", default="near", choices=["near", "pairs"], help="which groups --ov-focus draws from: focus_groups or pair_groups")
    ap.add_argument("--ov-rep", default="", help="series:factor,... repeat these overhead series (standing scans)")
    ap.add_argument("--cip-w", type=float, default=0.0, help="> 0: train the pusher head (can k in the pusher)")
    ap.add_argument("--cip-down-w", type=float, default=1.0, help="pusher head: weight of live frames with the head down")
    ap.add_argument("--rng-w", type=float, default=0.0, help="> 0: train the range head (distance bins, foot "
                    "elevation, colour-free cans by bearing; v16)")
    ap.add_argument("--ov-pos-w", default="", help="obj:weight,... position-loss weight per object on overhead frames (3 = yellow)")
    ap.add_argument("--ov-bear-w", default="", help="obj:weight,... extra bearing loss (radians) per object on overhead frames")
    ap.add_argument("--cam-frame", action="store_true", help="v18: camera-frame encoder (no pan input, positions "
                    "rotated analytically by the actual head pan; live frames mapped with pan_actual)")
    ap.add_argument("--lr", type=float, default=2e-3, help="peak lr of the one-cycle schedule")
    ap.add_argument("--aug-strong", action="store_true", help="illumination augmentation (white balance, saturation, gamma)")
    ap.add_argument("--finetune", default=None, help="tag of a trained encoder: start encoder + pusher + range head from it, all keep learning")
    ap.add_argument("--cip-live", default=None, help="live pusher-head frames npz (scripts/hexa_cip_ft_data.py), pusher loss only")
    ap.add_argument("--cip-live-before", type=int, default=0, help="only episodes with stamp < this (temporal holdout)")
    ap.add_argument("--cip-live-n", type=int, default=32)
    ap.add_argument("--cip-live-w", type=float, default=1.0)
    ap.add_argument("--cip-live-yw", type=float, default=4.0, help="weight of positives / hard negatives of --cip-live-cols")
    ap.add_argument("--cip-live-cols", default="1,3")
    ap.add_argument("--cip-live-focus", type=float, default=0.5, help="share of the cip-live frames drawn from the focus rows")
    ap.add_argument("--init", default=None, help="tag of a trained encoder: load and freeze it, train only the range head")
    ap.add_argument("--out", default=str(ROOT / "results" / "hexa_percept.jsonl"))
    return ap


def main():
    a = parser().parse_args()
    {"run": run, "real": real}[a.cmd](a)


if __name__ == "__main__":
    main()
