"""Bearing head for the camera-frame encoder v18c@1 (2026-12-24, HighLevel: 4b; diagnosis in LOGBUCH "v18c@1 staucht
Richtungen"). The encoder and all its heads stay frozen and bit-identical; a separate small net reads the bearing of the
4 cans and 2 goals from the CNN features BEFORE the 128-d latent, where the diagnosis still found it, and gives a
standard deviation per sighting. Stored in its own file hexa_bearing_<tag>_s<seed>.pt, so RL net and E3a see no change.

Output: bearing [n,6] from the robot centre in the robot frame (deg, left positive, as atan2(pos y, pos x)) and sd [n,6]
(deg). Meaningful only where the encoder reports the object (vis).

Training (needs the user's own go): data scripts/hexa_bearing_export.py. Batches half live, half sim; goal frames drawn
evenly over can in the pusher yes / no and five bearing bins, so the mean of the data pulls less to the centre. In half
of the frames the room (cells above / beside the table and the board) is swapped for the room of another frame, in
another 10 % for grey, so it cannot serve as a cue (user: never memorise the background).

    python -m netresearch.jobs submit --module hexa_bearing --workers 1 bearing_b1 -- --tag b1 --seed 0
    python -m netresearch.hexa_bearing --smoke          # code and speed check on random images, stores nothing
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import hexa_percept as hp

NF = 1152 + 1536
BG = 0                                                           # cell label "room" (scripts/hexa_goal_bg_test.py)


class BearingHead(nn.Module):
    def __init__(self, hid=256, drop=0.3):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(NF + 1, hid), nn.GELU(), nn.Dropout(drop), nn.Linear(hid, 12))
        self.register_buffer("mu", torch.zeros(NF))
        self.register_buffer("sd", torch.ones(NF))

    def forward(self, f, p, tilt):
        """-> bearing relative to the head [n,6] and log variance [n,6], in units of 10 deg"""
        x = (torch.cat([f, p], -1) - self.mu) / self.sd
        y = self.net(torch.cat([x, tilt[:, None] / 60.0], -1))
        return y[:, :6], y[:, 6:].clamp(-5.0, 3.0)


def head_path(tag, seed):
    return hp.share_dir() / f"hexa_bearing_{tag}_s{seed}.pt"


def load_head(tag):
    """'b1@0' or a path -> (head, name of the encoder it belongs to)"""
    p = Path(tag) if str(tag).endswith(".pt") else head_path(*(str(tag).split("@") + ["0"])[:2])
    ck = torch.load(p, map_location="cpu")
    H = BearingHead()
    H.load_state_dict(ck["state_dict"])
    return H.eval(), ck["encoder"]


@torch.no_grad()
def predict(E, H, fov, per, head, bs=1024):
    """head [n,2] = ACTUAL pan, tilt -> (bearing [n,6], sd [n,6]) in deg, robot frame"""
    B, S = [], []
    for j in range(0, len(fov), bs):
        hd = torch.from_numpy(np.ascontiguousarray(head[j:j + bs])).float()
        _, f, p = E.feats(torch.from_numpy(np.ascontiguousarray(fov[j:j + bs])),
                          torch.from_numpy(np.ascontiguousarray(per[j:j + bs])), hd)
        b, lv = H(f, p, hd[:, 1])
        B.append((10 * b + hd[:, :1]).numpy())
        S.append((10 * torch.exp(lv / 2)).numpy())
    return np.concatenate(B), np.concatenate(S)


def targets(D):
    """true bearing relative to the head, units of 10 deg"""
    b = np.degrees(np.arctan2(D["pos"][..., 1], D["pos"][..., 0])) - D["head"][:, :1]
    return (((b + 180) % 360 - 180) / 10).astype(np.float32)


def strata(D, idx, Y):
    """groups of frames drawn with equal probability: goal bearing bin x can in the pusher; plus frames with cans only"""
    g = D["m"][idx][:, 4:]
    b = np.where(g[:, 0], Y[idx, 4], Y[idx, 5]) * 10
    k = np.digitize(b, (-15, -5, 5, 15)) + 5 * D["hold"][idx]
    k = np.where(g.any(1), k, 10)
    return [idx[k == q] for q in range(11) if (k == q).sum() >= 20]


def swap_room(x, M, xo, Mo, mode):
    """room cells of x [n,3,h,w] -> those of xo (grey where xo has none) for mode 1, grey for mode 2; M labels [n,h,w]"""
    room = (M == BG) & (mode > 0)[:, None, None]
    src = np.where(((Mo == BG) & (mode == 1)[:, None, None])[:, None], xo, 128)
    return np.where(room[:, None], src, x).astype(np.uint8)


def train(E, D, updates, seed, lr=1e-3, n=128, beta=0.5, bg=(0.5, 0.1), log=True):
    torch.manual_seed(seed)
    g = np.random.default_rng(seed)
    Y, H = np.where(D["m"], targets(D), 0.0).astype(np.float32), BearingHead()   # unlabelled = nan, and nan * 0 = nan
    assert np.isfinite(Y).all()
    pools = [strata(D, np.flatnonzero((D["split"] == 0) & (D["live"] == v)), Y) for v in (True, False)]
    pools = [p for p in pools if p]
    allt = np.flatnonzero(D["split"] == 0)
    with torch.no_grad():
        j = g.choice(allt, min(4000, len(allt)), replace=False)
        _, f, p = E.feats(torch.from_numpy(D["fov"][j]), torch.from_numpy(D["per"][j]), torch.from_numpy(D["head"][j]))
        x = torch.cat([f, p], -1)
        H.mu.copy_(x.mean(0)); H.sd.copy_(x.std(0) + 0.05)
    opt = torch.optim.AdamW(H.net.parameters(), lr=lr, weight_decay=1e-2)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=updates)
    H.train()
    for u in range(updates):
        i = np.concatenate([[p[q][g.integers(len(p[q]))] for q in g.integers(0, len(p), n)] for p in pools])
        o = g.permutation(i)                                                           # frames that lend their room
        mode = g.choice(3, len(i), p=(1 - sum(bg), *bg))
        fov = swap_room(D["fov"][i], D["MF"][i], D["fov"][o], D["MF"][o], mode)
        per = swap_room(D["per"][i], D["MP"][i], D["per"][o], D["MP"][o], mode)
        hd = torch.from_numpy(D["head"][i])
        with torch.no_grad():
            fv, pv = hp.augment(torch.from_numpy(fov), torch.from_numpy(per), g)
            _, f, p = E.feats(fv, pv, hd)
        b, lv = H(f, p, hd[:, 1])
        m = torch.from_numpy(D["m"][i]).float() * torch.tensor([0.5] * 4 + [1.0] * 2)
        e2 = (b - torch.from_numpy(Y[i])) ** 2
        nll = 0.5 * (lv + e2 * torch.exp(-lv)) * torch.exp(lv).detach() ** beta        # beta-NLL: hard frames keep a gradient
        loss = (nll * m).sum() / m.sum().clamp(min=1)
        if not torch.isfinite(loss):
            raise RuntimeError(f"loss {loss.item()} at update {u + 1}")
        opt.zero_grad(); loss.backward()
        nn.utils.clip_grad_norm_(H.net.parameters(), 1.0)
        opt.step(); sched.step()
        if log and (u + 1) % 1000 == 0:
            print("update", u + 1, "loss", round(loss.item(), 4), flush=True)
    return H.eval()


def val_score(E, H, D):
    """validation runs (split 1), goals: Gaussian NLL and mean absolute error (deg), live and sim apart"""
    out = {}
    for nm, v in (("live", True), ("sim", False)):
        i = np.flatnonzero((D["split"] == 1) & (D["live"] == v) & D["m"][:, 4:].any(1))
        b, s = predict(E, H, D["fov"][i], D["per"][i], D["head"][i])
        t = 10 * targets({"pos": D["pos"][i], "head": D["head"][i]}) + D["head"][i][:, :1]
        m, e = D["m"][i][:, 4:], (b - t)[:, 4:]
        e = (e + 180) % 360 - 180
        out[nm] = {"n": int(m.sum()), "mae": round(float(np.abs(e[m]).mean()), 2),
                   "nll": round(float((np.log(s[:, 4:][m]) + 0.5 * (e[m] / s[:, 4:][m]) ** 2).mean()), 3)}
    return out


def fake(n=2000):
    g = np.random.default_rng(0)
    D = {"fov": g.integers(0, 256, (n, 3, 48, 48), np.uint8), "per": g.integers(0, 256, (n, 3, 16, 16), np.uint8),
            "head": np.zeros((n, 2), np.float32), "pos": g.uniform(0.2, 0.8, (n, 6, 2)).astype(np.float32),
            "m": g.random((n, 6)) < 0.5, "hold": g.random(n) < 0.5, "MF": g.integers(0, 3, (n, 48, 48), np.uint8),
            "MP": g.integers(0, 3, (n, 16, 16), np.uint8), "run": g.integers(0, 9, n), "live": g.random(n) < 0.5,
            "split": (g.random(n) < 0.2).astype(np.uint8)}
    D["pos"][~D["m"]] = np.nan                                                      # as in the export
    return D


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["run"], help="added by netresearch.jobs submit")
    ap.add_argument("--data", default="bearing_v1.npz")
    ap.add_argument("--encoder", default="v18c@1")
    ap.add_argument("--tag", default="b1")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--updates", type=int, default=10000)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--smoke", action="store_true", help="60 updates on random images, prints the speed, stores nothing")
    ap.add_argument("--out", default=str(hp.ROOT / "results" / "hexa_bearing.jsonl"))
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    t, s = (a.encoder.split("@") + ["0"])[:2]
    E = hp.Encoder()
    E.load_state_dict(torch.load(hp.enc_path(t, s), map_location="cpu")["state_dict"])
    E.eval()
    assert E.cam_frame, "camera-frame encoder needed"
    for q in E.parameters():
        q.requires_grad_(False)
    if a.smoke:
        before = {k: v.clone() for k, v in E.state_dict().items()}
        D, t0 = fake(), time.time()
        H = train(E, D, 60, 0, log=False)
        print("ms per update", round((time.time() - t0) / 60 * 1000, 1), "val on random images", val_score(E, H, D),
              "encoder unchanged", all(torch.equal(v, before[k]) for k, v in E.state_dict().items()))
        return
    z = np.load(hp.share_dir() / a.data)
    D = {k: z[k] for k in z.files}
    assert not (set(D["run"][D["live"] & (D["split"] == 2)]) & set(D["run"][D["live"] & (D["split"] < 2)]))
    t0 = time.time()
    H = train(E, D, a.updates, a.seed)
    p = head_path(a.tag, a.seed)
    torch.save({"state_dict": H.state_dict(), "encoder": a.encoder, "data": a.data, "updates": a.updates}, p)
    row = {"tag": a.tag, "seed": a.seed, "encoder": a.encoder, "data": a.data, "updates": a.updates,
           "minutes": round((time.time() - t0) / 60, 1), "val": val_score(E, H, D), "weights": p.name}
    print(json.dumps(row), flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
