"""Does the hexapod's picture net gain from more pixels? (user 2026-12-26) Fovea 48 / 64 / 128 cells, same field of view.

The live camera delivers 320x240; the robot keeps 48x48 (fovea: sharp core of +-8.5 deg, coarse ring up to the picture
edge) + 16x16 (periphery). Here new sim pictures (HexaPush sim_s1_v7, --real-look scenes) are rendered at 640x480,
averaged down to 320x240 and stored as JPEG q90 like the live raw frames; every arm gets its fovea from the SAME stored
picture, with the same warp (retina_v1), only cut into more cells:

    r48    today's fovea (retina_v1 unchanged), today's CNN
    r64    64x64, the same CNN (4x4 instead of 3x3 cells at the end)
    r128   128x128, one more stride-2 stage in front, then as r64
    r48up  the 48x48 fovea blown up to 128x128 through the net of r128: control for net size, no new information
    u48    48x48 cells spread evenly over the picture, the net of r48: far cans and goals stand at the upper picture edge,
           which the warp squeezes - is it the number of cells or where they are?
    u64    64x64 spread evenly, the net of r64          (follow-up 2026-12-26: u48 beat r48, so more cells once more, without
    u96    96x96 spread evenly, one more stride-2 stage in front, then the net of r48                                the warp)
    u48up  the pictures of u48 blown up to 96x96 through the net of u96: control for net size

Periphery 16x16, tilt, labels, scenes, order of the batches and updates are the same in every arm. The head sits directly
on the CNN features (no 128-d latent, which loses bearings, LOGBUCH 2026-12-24): per can and goal the bearing from the
lens relative to the camera axis, log distance, both with a variance (beta-NLL), and visibility.

    python -m netresearch.jobs submit --module hexa_res --workers 14 res_v1 -- --hexapush <commit>
    python -m netresearch.hexa_res run --smoke --workers 4            (HEXAPUSH_DIR = a checkout; tiny, stores nothing)

Rows: results/hexa_res.jsonl, one per arm and seed; weights on the share as hexa_res_<arm>_s<seed>.pt. The pictures stay
in <repo>/data/hexa_res_<name>/ of the computing machine (sim only, about 1 GB)."""
import argparse
import io
import json
import math
import os
import sys
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import hexa_percept as hp

LENS_X, LENS_Z, PITCH = 0.045, 0.14, -7.5            # HexaPush GEOMETRY_V6
FOVY, HFOV = 41.0, hp.HFOV
CAN_R = 0.0375
CORE_DEG = 8.5                                       # half width of the fovea's sharp core
ARMS = {"r48": (48, None), "r64": (64, None), "r128": (128, None), "r48up": (48, 128), "u48": (48, None),
        "u64": (64, None), "u96": (96, None), "u48up": (48, 96)}
SPLITS = {"train": (0, 120 / 140), "val": (120 / 140, 130 / 140), "test": (130 / 140, 1.0)}


# ------------------------------------------------------------------ labels
def labels(pos, head):
    """pos [n,6,2] robot frame, head [n,2] ACTUAL pan, tilt -> bearing from the lens relative to the camera axis [n,6]
    (deg), distance from the lens [n,6] (m), visible [n,6]: inside the picture and, for cans, centre not covered by a
    nearer can."""
    a = np.radians(head[:, :1])
    x = np.cos(a) * pos[..., 0] + np.sin(a) * pos[..., 1] - LENS_X
    y = -np.sin(a) * pos[..., 0] + np.cos(a) * pos[..., 1]
    b, r = np.degrees(np.arctan2(y, x)), np.maximum(np.hypot(x, y), 0.02)
    half = np.where(np.arange(6) < 4, CAN_R, 0.105)
    c = head[:, 1:2] + PITCH
    lo, hi = (np.degrees(np.arctan2(z - LENS_Z, r)) for z in (0.0, np.where(np.arange(6) < 4, 0.11, 0.15)))
    v = (np.abs(b) < HFOV / 2 + 0.5 * np.degrees(np.arctan2(half, r))) & (hi >= c - FOVY / 2) & (lo <= c + FOVY / 2)
    for k in range(4):
        for j in range(4):
            if j != k:
                v[:, k] &= ~((r[:, j] < r[:, k]) & (np.abs(b[:, j] - b[:, k]) < np.degrees(np.arctan2(CAN_R, r[:, j]))) & (np.abs(b[:, j]) < 60))
    return b.astype(np.float32), r.astype(np.float32), v


# ------------------------------------------------------------------ pictures
def edges(dim, n):
    """cell borders (float px) of retina_v1's warp along one axis, cut into n instead of 48 cells"""
    canon = {240: 480, 480: 480, 320: 640, 640: 640}[dim]
    half = dim / 2
    core = 96.0 * dim / canon
    step, span = core / 16, half - core
    q = max(0.0, (span - step * 8) / 64)
    lin = min(step, span / 8)
    u = np.linspace(-24, 24, n + 1)
    a = np.abs(u)
    d = np.maximum(a - 16, 0)
    return half + np.sign(u) * np.where(a <= 16, a * step, core + lin * d + q * d * d)


def fovea(img, n, even=False):
    """[H,W,3] uint8 -> [3,n,n] uint8, exact area means over cells with fractional borders"""
    h, w = img.shape[:2]
    S = np.zeros((h + 1, w + 1, 3))
    S[1:, 1:] = img.astype(np.float64).cumsum(0).cumsum(1)
    cut = (lambda d: np.linspace(0, d, n + 1)) if even else (lambda d: edges(d, n).clip(0, d))
    ey, ex = cut(h), cut(w)
    iy, ix = np.minimum(ey.astype(int), h - 1), np.minimum(ex.astype(int), w - 1)
    fy, fx = (ey - iy)[:, None, None], (ex - ix)[None, :, None]
    R = S[iy] * (1 - fy) + S[iy + 1] * fy
    C = R[:, ix] * (1 - fx) + R[:, ix + 1] * fx
    m = np.diff(np.diff(C, axis=0), axis=1) / (np.diff(ey)[:, None, None] * np.diff(ex)[None, :, None])
    return np.clip(np.rint(m), 0, 255).astype(np.uint8).transpose(2, 0, 1)


def retina(img, arm):
    from sim.retina import extract_retina_v1
    f, p = extract_retina_v1(img)
    n, even = ARMS[arm][0], arm[0] == "u"
    return (fovea(img, n, even) if even or n != 48 else f), p


def _to_even(dim, mode):
    """[48,48]: evenly spread cells as weighted sums of retina_v1's cells along one axis of dim px. The picture in
    between is taken as linear between the cell centres ("linear") or as constant inside a cell ("const")"""
    e = edges(dim, 48).clip(0, dim)
    m, x = (e[1:] + e[:-1]) / 2, (np.arange(dim * 8) + 0.5) / 8            # 8 samples per pixel
    I = np.eye(48)
    P = np.stack([np.interp(x, m, I[k]) for k in range(48)], 1) if mode == "linear" else I[np.clip(np.searchsorted(e, x) - 1, 0, 47)]
    c = np.minimum((x * 48 / dim).astype(int), 47)
    return np.stack([P[c == k].mean(0) for k in range(48)])


def to_even(fov, mode="linear", h=240, w=320):
    """stored retina_v1 foveas [n,3,48,48] uint8 -> what u48 would have seen, as far as the warp kept it: exact enough in
    the core (0.54 deg cells), blurred at the picture edge (up to 3.5 deg)"""
    y = np.einsum("ij,ncjk,lk->ncil", _to_even(h, mode), fov.astype(np.float64), _to_even(w, mode), optimize=True)
    return np.clip(np.rint(y), 0, 255).astype(np.uint8)


def add_path(hx):
    if str(hx) not in sys.path:
        sys.path.insert(0, str(hx))


# ------------------------------------------------------------------ export
def export_part(job):
    hx, out, seed, frames, every = job
    if Path(out).exists():
        return 0
    add_path(hx)
    from PIL import Image
    import sim.hexapush_sim as H
    from sim.policies import Babble, GtExpert
    rand = H.Randomization(can_bands_p=0.0, can_light_lid_p=0.0, can_rim_p=0.9, can_real_rgb_p=0.7, can_rubber_p=1.0,
                           clutter_p=0.8, goal_look_p=0.8, real_look_p=0.9, yellow_corner_p=0.8, camera_look=True)
    s = H.HexaPushSim(H.SimConfig(max_steps=300, spec="sim_s1_v7", rand=rand), seed=seed)
    drawn, blind = s.cfg, replace(s.cfg, render=False)
    rng, last = np.random.default_rng(seed + 10_000), {}
    ret = H.extract_retina_v1

    def grab(img):
        last["img"] = img
        return ret(img)
    H.extract_retina_v1 = grab
    rec, ep = {k: [] for k in ("jpg", "pos", "head", "hold", "ep")}, 0
    while len(rec["jpg"]) < frames:
        s.cfg = drawn
        obs = s.reset(None)
        pol = GtExpert() if ep % 2 else Babble(rng, p_look=0.35, looks=(9, 10, 9, 10, 11, 12))
        t, nxt = 0, int(rng.integers(1, every + 1))
        while True:
            s.cfg = drawn if (t + 1) == nxt else blind      # only the pictures that are kept are drawn
            obs, done, _ = s.step(int(pol(s, obs)))
            t += 1
            if t == nxt:
                nxt += int(rng.integers(every // 2, every * 3 // 2 + 1))
                g = s.gt()
                im = np.rint(last["img"].reshape(240, 2, 320, 2, 3).mean((1, 3))).astype(np.uint8)
                b = io.BytesIO()
                Image.fromarray(im).save(b, "JPEG", quality=90)
                rec["jpg"].append(np.frombuffer(b.getvalue(), np.uint8))
                pose = g["gt_robot_xy_yaw"]
                rec["pos"].append(np.concatenate([hp.to_robot(g["gt_cans_xy"], pose), hp.to_robot(g["gt_goals_xy"], pose)]))
                rec["head"].append(g["gt_head_pan_tilt_deg"])
                rec["hold"].append(bool(np.any(g["gt_can_in_pusher"])))
                rec["ep"].append(seed * 10_000 + ep)
            if done:
                break
        ep += 1
    s.cfg = drawn
    s.close()
    tmp = str(out)[:-4] + ".tmp.npz"
    np.savez(tmp, jpeg=np.concatenate(rec["jpg"]), offsets=np.cumsum([0] + [len(j) for j in rec["jpg"]]),
             pos=np.stack(rec["pos"]).astype(np.float32), head=np.stack(rec["head"]).astype(np.float32),
             hold=np.array(rec["hold"]), ep=np.array(rec["ep"]))
    os.replace(tmp, out)
    return len(rec["jpg"])


def decode_part(job):
    hx, f, arm = job
    add_path(hx)
    from PIL import Image
    with np.load(f) as z:
        J, o = z["jpeg"], z["offsets"]
        D = {k: z[k] for k in ("pos", "head", "hold", "ep")}
    X = [retina(np.asarray(Image.open(io.BytesIO(J[o[i]:o[i + 1]].tobytes()))), arm) for i in range(len(o) - 1)]
    D["fov"], D["per"] = np.stack([x[0] for x in X]), np.stack([x[1] for x in X])
    return D


def load(hx, files, arm, workers):
    with Pool(workers) as p:
        P = p.map(decode_part, [(hx, str(f), arm) for f in files], chunksize=1)
    D = {k: np.concatenate([q[k] for q in P]) for k in P[0]}
    D["b"], D["r"], D["v"] = labels(D["pos"], D["head"])
    return D


# ------------------------------------------------------------------ net
class Net(nn.Module):
    def __init__(self, arm):
        super().__init__()
        n, self.up = ARMS[arm]
        m = self.up or n
        big = m >= 96
        c = lambda i, o: nn.Sequential(nn.Conv2d(i, o, 3, 2, 1), nn.GELU())
        self.fov = nn.Sequential(*([c(3, 16), c(16, 32)] if big else [c(3, 32)]), c(32, 64), c(64, 96), c(96, 128), nn.Flatten())
        self.per = nn.Sequential(nn.Conv2d(3, 32, 3, 1, 1), nn.GELU(), c(32, 64), c(64, 96), nn.Flatten())
        k = 128 * (m // (32 if big else 16)) ** 2
        self.body = nn.Sequential(nn.Linear(k + 1536 + 1, 512), nn.GELU(), nn.Linear(512, 30))

    def forward(self, fov, per, tilt):
        """-> bearing [n,6] (10 deg), log distance [n,6], their log variances [n,6] each, visibility logit [n,6]"""
        f = fov.float() / 255.0
        if self.up:
            f = nn.functional.interpolate(f, size=(self.up, self.up), mode="bilinear", align_corners=False)
        y = self.body(torch.cat([self.fov(f), self.per(per.float() / 255.0), tilt[:, None] / 60.0], -1)).view(-1, 5, 6)
        return y[:, 0], y[:, 1], y[:, 2].clamp(-6, 3), y[:, 3].clamp(-6, 3), y[:, 4]


def beta_nll(e2, lv, w):
    return ((0.5 * (lv + e2 * torch.exp(-lv)) * torch.exp(lv).detach() ** 0.5) * w).sum() / w.sum().clamp(min=1)


def train(D, arm, seed, updates, lr=2e-3, n=128):
    torch.manual_seed(seed)
    g = np.random.default_rng(seed)
    N = Net(arm)
    opt = torch.optim.AdamW(N.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=updates)
    for u in range(updates):
        i = g.integers(0, len(D["b"]), n)
        f, p = hp.augment(torch.from_numpy(D["fov"][i]), torch.from_numpy(D["per"][i]), g)
        b, l, vb, vl, v = N(f, p, torch.from_numpy(D["head"][i, 1]))
        V = torch.from_numpy(D["v"][i]).float()
        eb = (b - torch.from_numpy(D["b"][i]) / 10) * V                     # invisible things behind the robot do not count
        el = (l - torch.log(torch.from_numpy(D["r"][i]))) * V / 0.3
        loss = beta_nll(eb ** 2, vb, V) + beta_nll(el ** 2, vl, V) + nn.functional.binary_cross_entropy_with_logits(v, V)
        if not torch.isfinite(loss):
            raise RuntimeError(f"loss {loss.item()} at update {u + 1}")
        opt.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(N.parameters(), 5.0)
        opt.step()
        sched.step()
        if (u + 1) % 1000 == 0:
            print(arm, "seed", seed, "update", u + 1, "loss", round(loss.item(), 4), flush=True)
    return N.eval()


# ------------------------------------------------------------------ scoring
@torch.no_grad()
def predict(N, D, bs=512):
    o = []
    for j in range(0, len(D["b"]), bs):
        s = slice(j, j + bs)
        o.append([x.numpy() for x in N(torch.from_numpy(D["fov"][s]), torch.from_numpy(D["per"][s]), torch.from_numpy(D["head"][s, 1]))])
    b, l, vb, vl, v = (np.concatenate(x) for x in zip(*o))
    return {"b": 10 * b, "r": np.exp(l), "sb": 10 * np.exp(vb / 2), "p": v}


ZONES = {"all": lambda b, r: r > 0, "near": lambda b, r: r < 0.3, "mid": lambda b, r: (r >= 0.3) & (r < 0.8),
         "far": lambda b, r: r >= 0.8, "core": lambda b, r: np.abs(b) <= CORE_DEG, "edge": lambda b, r: np.abs(b) > CORE_DEG}


def score(D, P, thr=None, mask=None):
    """mean |bearing error| (deg), median / mean |distance error| (%), median position error (cm), recall at the
    threshold with 2 % false alarms, per kind and zone; things whose centre lies in the picture"""
    ok = D["v"] & (np.abs(D["b"]) < HFOV / 2) if mask is None else D["v"] & (np.abs(D["b"]) < HFOV / 2) & mask
    no = ~D["v"] if mask is None else ~D["v"] & mask
    if thr is None:
        thr = [float(np.quantile(P["p"][:, s][no[:, s]], 0.98)) for s in (slice(0, 4), slice(4, 6))]
    out = {"thr": thr}
    eb = np.abs(P["b"] - D["b"])
    er = np.abs(P["r"] / D["r"] - 1)
    a, q = np.radians(D["b"]), np.radians(P["b"])
    ep = np.hypot(P["r"] * np.cos(q) - D["r"] * np.cos(a), P["r"] * np.sin(q) - D["r"] * np.sin(a)) * 100
    kind = {"cans": np.arange(6) < 4, "goals": np.arange(6) >= 4, "both": np.arange(6) >= 0}
    hit = P["p"] > np.where(np.arange(6) < 4, thr[0], thr[1])
    for kn, k in kind.items():
        for z, f in ZONES.items():
            w = ok & k & f(D["b"], D["r"])
            if w.sum() >= 30:
                out[f"{kn}_{z}"] = {"n": int(w.sum()), "bear": round(float(eb[w].mean()), 3), "bear_med": round(float(np.median(eb[w])), 3),
                                    "dist%": round(100 * float(er[w].mean()), 2), "pos_med_cm": round(float(np.median(ep[w])), 2),
                                    "recall": round(float(hit[w].mean()), 4)}
        out[f"{kn}_false"] = round(float(hit[no & k].mean()), 4)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["run"])
    ap.add_argument("--hexapush", default="", help="HexaPush commit, checked out on the worker PC (never use it locally, that checkout is shared); empty: HEXAPUSH_DIR as it is")
    ap.add_argument("--name", default="v1")
    ap.add_argument("--frames", type=int, default=112000)
    ap.add_argument("--part", type=int, default=800, help="pictures per file (= unit of the split)")
    ap.add_argument("--every", type=int, default=4, help="mean number of steps between two kept pictures")
    ap.add_argument("--arms", nargs="+", default=["r48", "r64", "r128", "r48up", "u48"])
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1])
    ap.add_argument("--updates", type=int, default=20000)
    ap.add_argument("--workers", type=int, default=14)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--out", default=str(hp.ROOT / "results" / "hexa_res.jsonl"))
    a = ap.parse_args()
    if a.smoke:
        a.name, a.frames, a.part, a.updates, a.seeds = "smoke", 400, 20, 40, a.seeds[:1]
    if a.hexapush:
        from .hexa_remote import ensure_packages            # worker only: the checkout user 2026-12-21 named for jobs
        from .hexa_rl import HEXAPUSH, pin_hexapush
        ensure_packages()
        a.hexapush, hx = pin_hexapush(a.hexapush), HEXAPUSH
    else:
        hx = Path(os.environ["HEXAPUSH_DIR"])
    add_path(hx)
    d = hp.ROOT / "data" / f"hexa_res_{a.name}"
    d.mkdir(parents=True, exist_ok=True)
    parts = a.frames // a.part
    files = [d / f"part_{i:04d}.npz" for i in range(parts)]
    t0 = time.time()
    with Pool(a.workers) as p:                              # simulator seeds 500000 + i: never used by other exports
        for k, _ in enumerate(p.imap_unordered(export_part, [(hx, str(f), 500_000 + i, a.part, a.every) for i, f in enumerate(files)])):
            if (k + 1) % 14 == 0:
                print("rendered", k + 1, "of", parts, "files,", round((time.time() - t0) / 60, 1), "min", flush=True)
    done = set()
    if Path(a.out).exists() and not a.smoke:
        done = {(r["arm"], r["seed"]) for r in map(json.loads, open(a.out, encoding="utf-8"))}
    torch.set_num_threads(a.workers)
    cut = {k: files[round(lo * parts):round(hi * parts)] for k, (lo, hi) in SPLITS.items()}
    for seed in a.seeds:
        for arm in a.arms:
            if (arm, seed) in done:
                continue
            t0 = time.time()
            D = load(hx, cut["train"], arm, a.workers)
            t1 = time.time()
            N = train(D, arm, seed, a.updates)
            j = np.random.default_rng(0).choice(len(D["b"]), min(8000, len(D["b"])), replace=False)
            sub = {k: x[j] for k, x in D.items()}
            del D
            va, te = load(hx, cut["val"], arm, a.workers), load(hx, cut["test"], arm, a.workers)
            sv = score(va, predict(N, va))                   # the threshold comes from the validation part
            row = {"arm": arm, "seed": seed, "name": a.name, "updates": a.updates, "frames": a.frames, "hexapush": a.hexapush,
                   "params": sum(q.numel() for q in N.parameters()), "load_min": round((t1 - t0) / 60, 1),
                   "train_min": round((time.time() - t1) / 60, 1), "train_part": score(sub, predict(N, sub), sv["thr"])["both_all"],
                   "val": sv, "test": score(te, predict(N, te), sv["thr"])}
            if not a.smoke:
                torch.save({"state_dict": N.state_dict(), "arm": arm, "thr": sv["thr"], "name": a.name}, hp.share_dir() / f"hexa_res_{arm}_s{seed}.pt")
                Path(a.out).parent.mkdir(parents=True, exist_ok=True)
                with open(a.out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
            print(json.dumps(row)[:1500] if a.smoke else json.dumps({k: row[k] for k in ("arm", "seed", "train_min", "train_part")}), flush=True)


if __name__ == "__main__":
    main()
