"""N2 (HexaPush SPEC 0.3 section 7.2/7.5): learned E3a space memory vs the explicit reference E3aB1.

Task-free recurrent filter, trained on real live_fsm episodes with overhead truth (episodes that start at home), held
out vh12-vh14 + vt01-vt04 (the 28 test episodes of the B1 study), validation vh05 + vh06 + vc02 (model selection).

Input per step (no gt): encoder outputs of v17t (per object: seen = vis > 0.5 and |pan| < 7.5 deg, range, bearing
cos/sin, vis prob), previous executed action one-hot + gait cycles, head pan/tilt, start yaw (cos/sin, given by the
caller like E3aB1's yaw0). Variants:
  G1  GRU on these inputs
  G2  G1 + the frozen 128-d encoder latent
  H1  G1 + the E3aB1 state of the same step (pose, cov, can map) -> learns a correction of B1
Output: pose (x, y, yaw) + diagonal log-variance, 4 cans in world frame + diagonal log-variance (Gaussian NLL).
A can counts as known once the encoder has seen it (same rule as E3aB1), age = steps since last sighting.
Augmentation (training only): world rotated by 180 deg (goal identities swapped, start yaw pi; exact physics, not for
G2 whose latent carries the goal identity), input noise (bearing 3 deg, range 5 %, 5 % dropped sightings).

  python scripts/hexa_e3a_learn.py --kinds G1 G2 H1 --seeds 0 1 [--test] [--out results/hexa_e3a_learn.jsonl]
"""
import argparse, json, math, sys, time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import hexa_overhead_export as ex  # noqa: E402
from hexa_e3a_bench import cache, metrics  # noqa: E402
from netresearch.hexa_e3a import E3aB1, meas, wrap  # noqa: E402

TEST = "vh12 vh13 vh14 vt01 vt02 vt03 vt04".split()
VAL = "vh05 vh06 vc02".split()
BAD = {"1797451140": {3: 16}}
PAN_MAX = 7.5
SWAP = [0, 1, 2, 3, 5, 4]


def home_start(e):
    ok = e["gt_valid"]
    if not ok.any():
        return False
    i = int(np.argmax(ok))
    g = e["gt_robot_xy_yaw"][i]
    return i <= 3 and math.hypot(g[0], g[1]) < 0.10 and abs(math.degrees(g[2])) < 25


def episodes():
    tr, va, te = [], [], []
    for se, sts in ex.LATER.items():
        for st in sts.split():
            fs = list(ex.EP.glob(f"live_fsm_*_{st}.npz"))
            if not fs:
                continue
            e = np.load(fs[0])
            if se in TEST:
                te.append(st)
            elif home_start(e):
                (va if se in VAL else tr).append(st)
    return tr, va, te


def build(st, enc, rot=False, rng=None):
    """One episode -> dict of arrays: x [T,F] (G1 features), lat [T,128], b1 [T,27], targets and masks."""
    e = np.load(next(ex.EP.glob(f"live_fsm_*_{st}.npz")))
    o = cache(enc, st)
    T = len(e["action_id"])
    pan = e["head_pan_deg"].astype(np.float32)
    tilt = e["head_tilt_deg"].astype(np.float32)
    acts = e["action_id"].astype(int)
    cyc = e["amount_cycles"].astype(np.float32) if "amount_cycles" in e.files else np.ones(T, np.float32)
    yaw0 = math.pi if rot else 0.0
    f = E3aB1(start="home", yaw0=yaw0, pan_max=PAN_MAX)
    X, B, SEEN = [], [], []
    for t in range(T):
        r, b = meas(o["pos"][t], o["dist"][t])
        vp = o["vis"][t].astype(np.float64)
        seen = (vp > 0.5) & (abs(pan[t]) < PAN_MAX)
        if rng is not None:
            b = b + rng.normal(0, math.radians(3.0), 6)
            r = r * np.exp(rng.normal(0, 0.05, 6))
            seen = seen & (rng.random(6) > 0.05)
        if rot:
            r, b, vp, seen = r[SWAP], b[SWAP], vp[SWAP], seen[SWAP]
        s = seen.astype(np.float32)
        obj = np.stack([s, s * np.minimum(r, 2.0), s * np.cos(b), s * np.sin(b), vp], -1).reshape(-1)
        a = acts[t - 1] if t > 0 else 13
        oh = np.zeros(14, np.float32); oh[min(int(a), 13)] = 1
        c = cyc[t - 1] if t > 0 else 0.0
        X.append(np.r_[obj, oh, c, pan[t] / 60, tilt[t] / 60, math.cos(yaw0), math.sin(yaw0)].astype(np.float32))
        SEEN.append(seen[:4].copy())
        # E3aB1 on exactly these (noisy, possibly rotated) observations
        pos = np.stack([r * np.cos(b), r * np.sin(b)], -1)
        stt = f.step({"pos": pos, "vis_prob": np.where(seen, 0.9, 0.1), "dist_cls": r, "prev_action_id": int(a),
                      "prev_amount_cycles": float(c), "head_pan_deg": 0.0})
        x = stt["pose_xy_yaw"]
        known = ~np.isnan(stt["cans_world_xy"][:, 0])
        cw = np.nan_to_num(stt["cans_world_xy"])
        sd = np.sqrt(np.stack([stt["cov_cans_world"][:, 0, 0], stt["cov_cans_world"][:, 1, 1]], -1)) * known[:, None]
        B.append(np.r_[x[:2], math.cos(x[2]), math.sin(x[2]), np.sqrt(np.diag(stt["cov_pose"])),
                       cw.reshape(-1), known, np.minimum(sd, 1.0).reshape(-1)].astype(np.float32))
    SEEN = np.array(SEEN)
    known = np.maximum.accumulate(SEEN, 0)
    age = np.full((T, 4), -1)
    for k in range(4):
        last = -1
        for t in range(T):
            if SEEN[t, k]:
                last = t
            age[t, k] = t - last if last >= 0 else -1
    g = e["gt_robot_xy_yaw"].astype(np.float32).copy()
    cans = e["gt_cans_xy"].astype(np.float32).copy()
    if rot:
        g[:, :2] *= -1; g[:, 2] = wrap(g[:, 2] + np.pi); cans *= -1
    okp = e["gt_valid"] & (np.abs(e["gt_dt_ms"]) <= 60.0)
    cm = e["gt_cans_valid"].copy()
    for k, f0 in BAD.get(st, {}).items():
        cm[f0:, k] = False
    return {"x": np.array(X), "lat": o["latent"].astype(np.float32), "b1": np.array(B), "g": g, "cans": cans,
            "okp": okp, "cm": cm & known & okp[:, None], "known": known, "age": age, "st": st, "rot": rot}


class Net(nn.Module):
    def __init__(self, nin, hid=160):
        super().__init__()
        self.inp = nn.Sequential(nn.Linear(nin, hid), nn.ReLU())
        self.gru = nn.GRU(hid, hid, batch_first=True)
        self.out = nn.Linear(hid, 4 + 3 + 8 + 8)

    def forward(self, x):
        h, _ = self.gru(self.inp(x))
        y = self.out(h)
        return {"xy": y[..., 0:2], "cs": y[..., 2:4], "lvp": y[..., 4:7].clamp(-12, 2),
                "cans": y[..., 7:15].unflatten(-1, (4, 2)), "lvc": y[..., 15:23].unflatten(-1, (4, 2)).clamp(-12, 2)}


def feats(d, kind):
    x = d["x"]
    if kind == "G2":
        x = np.c_[x, d["lat"]]
    if kind == "H1":
        x = np.c_[x, d["b1"]]
    return x


def batch(ds, kind):
    T = max(len(d["x"]) for d in ds)
    n = len(ds)
    F = feats(ds[0], kind).shape[1]
    X = np.zeros((n, T, F), np.float32); G = np.zeros((n, T, 3), np.float32); C = np.zeros((n, T, 4, 2), np.float32)
    MP = np.zeros((n, T), np.float32); MC = np.zeros((n, T, 4), np.float32)
    for i, d in enumerate(ds):
        L = len(d["x"])
        X[i, :L] = np.nan_to_num(feats(d, kind)); G[i, :L] = np.nan_to_num(d["g"]); C[i, :L] = np.nan_to_num(d["cans"])
        MP[i, :L] = d["okp"]; MC[i, :L] = d["cm"]
    return [torch.from_numpy(a) for a in (X, G, C, MP, MC)]


def nll(out, G, C, MP, MC):
    e_xy = out["xy"] - G[..., :2]
    yaw = torch.atan2(out["cs"][..., 1], out["cs"][..., 0])
    e_y = torch.remainder(yaw - G[..., 2] + math.pi, 2 * math.pi) - math.pi
    e = torch.cat([e_xy, e_y[..., None]], -1)
    lp = (0.5 * (e ** 2 / out["lvp"].exp() + out["lvp"])).sum(-1)
    lp = (lp * MP).sum() / MP.sum().clamp(min=1)
    ec = out["cans"] - C
    lc = (0.5 * (ec ** 2 / out["lvc"].exp() + out["lvc"])).sum(-1)
    lc = (lc * MC).sum() / MC.sum().clamp(min=1)
    norm = (out["cs"].norm(dim=-1) - 1).pow(2).mean()
    return lp + lc + 0.1 * norm


def train(kind, seed, tr, va, epochs, log):
    torch.manual_seed(seed); np.random.seed(seed)
    net = Net(feats(tr[0], kind).shape[1])
    opt = torch.optim.Adam(net.parameters(), lr=2e-3, weight_decay=1e-5)
    Vb = batch(va, kind)
    best, best_state = 1e9, None
    for ep in range(epochs):
        net.train()
        idx = np.random.permutation(len(tr))
        for j in range(0, len(idx), 16):
            X, G, C, MP, MC = batch([tr[i] for i in idx[j:j + 16]], kind)
            loss = nll(net(X), G, C, MP, MC)
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step()
        net.eval()
        with torch.no_grad():
            v = float(nll(net(Vb[0]), *Vb[1:]))
        if v < best:
            best, best_state = v, {k: t.clone() for k, t in net.state_dict().items()}
        if ep % 10 == 0 or ep == epochs - 1:
            print(f"{kind} s{seed} ep {ep} train {float(loss.detach()):.3f} val {v:.3f} best {best:.3f}", flush=True, file=log)
    net.load_state_dict(best_state)
    return net, best


def recs(net, d, kind):
    with torch.no_grad():
        o = net(torch.from_numpy(np.nan_to_num(feats(d, kind)))[None])
    xy, cs = o["xy"][0].numpy(), o["cs"][0].numpy()
    vp, cans, vc = o["lvp"][0].exp().numpy(), o["cans"][0].numpy(), o["lvc"][0].exp().numpy()
    rec = []
    for t in range(len(xy)):
        x = np.r_[xy[t], math.atan2(cs[t, 1], cs[t, 0])]
        m = np.where(d["known"][t][:, None], cans[t], np.nan)
        S = np.stack([np.diag(vc[t, k]) for k in range(4)])
        rec.append((x, np.diag(vp[t]), True, m, S, d["age"][t]))
    return rec


def evaluate(net, ds, kind):
    eps = [(d["st"], np.load(next(ex.EP.glob(f"live_fsm_*_{d['st']}.npz"))), None, recs(net, d, kind)) for d in ds]
    return metrics(eps, BAD)


def b1_metrics(sts, enc):
    from hexa_e3a_bench import run_episode_cls
    eps = []
    for st in sts:
        e, o, rec = run_episode_cls(st, enc, "home:nopush")
        eps.append((st, e, o, rec))
    return metrics(eps, BAD)


KEYS = ["pose_err_cm_median", "pose_err_cm_p90", "yaw_err_deg_median", "yaw_err_deg_p90", "pose_cov90",
        "pose_err_cm_p90_home", "can_err_cm_median_in_view", "can_err_cm_p90_in_view", "can_err_cm_median_remembered",
        "can_err_cm_p90_remembered", "can_known_share", "can_cov90"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--enc", default="v17t")
    ap.add_argument("--kinds", nargs="+", default=["G1", "G2", "H1"])
    ap.add_argument("--seeds", nargs="+", type=int, default=[0, 1])
    ap.add_argument("--epochs", type=int, default=120)
    ap.add_argument("--test", action="store_true", help="also evaluate on the held-out 28 episodes (once)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    tr_st, va_st, te_st = episodes()
    print(f"episodes train {len(tr_st)} val {len(va_st)} test {len(te_st)}", flush=True)
    t0 = time.time()
    rng = np.random.default_rng(123)
    tr_all = []
    for st in tr_st:
        for rot in (False, True):
            for _ in range(2):
                tr_all.append(build(st, a.enc, rot, rng))
    va = [build(st, a.enc) for st in va_st]
    te = [build(st, a.enc) for st in te_st] if a.test else []
    print(f"built in {time.time() - t0:.0f}s", flush=True)
    print("B1 val", json.dumps({k: metrics_b1 for k, metrics_b1 in b1_metrics(va_st, a.enc).items() if k in KEYS}), flush=True)
    for kind in a.kinds:
        tr = [d for d in tr_all if not (kind == "G2" and d["rot"])]
        for seed in a.seeds:
            net, best = train(kind, seed, tr, va, a.epochs, sys.stdout)
            row = {"kind": kind, "seed": seed, "enc": a.enc, "val_nll": round(best, 4), "n_train": len(tr),
                   "val": {k: v for k, v in evaluate(net, va, kind).items() if k in KEYS}}
            if a.test:
                row["test"] = {k: v for k, v in evaluate(net, te, kind).items() if k in KEYS}
            print(json.dumps(row), flush=True)
            if a.out:
                with open(a.out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
