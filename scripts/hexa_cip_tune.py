"""Retrain the pusher head ("can k in the pusher", op hexa_cip) on live frames with overhead truth, for yellow.

ProveNet (user request 2026-12-13): the pixel bit can_in_pusher fires for yellow 20-40 cm before the can (the yellow can
tints the wooden pocket yellow-green via AWB), and the learned head of v14 hardly ever says "yellow in the pusher", so the
pixel bit cannot be gated by it. Here the encoder stays FROZEN and only the linear head on its latent is retrained:
  - labels gt_can_in_pusher (overhead oracle, trusted where the can is tracked), all live_fsm episodes from s5 on;
  - yellow column weight --yw on positives and on hard negatives = frames with the pixel bit set while yellow is
    trusted, not in the pusher and > 0.22 m from the robot centre;
  - L2 pull towards the encoder's old head (--l2) so red / green / blue stay where they were.
Cross-check: 5 folds by yellow-task episode (task 6 / 7); per threshold: frames, capture events (an episode where yellow
is in the pusher with the pixel bit set: held if p >= thr on at least one of those frames) and the hard negatives.
The final head (all episodes) is written as a copy of the encoder checkpoint, tag <base>cy, with cip_thr.

    python scripts/hexa_cip_tune.py --bases v14 v16a --out results/hexa_cip_tune.jsonl [--save v16a]

2026-12-14 (h1-h9, ProveNet): --cols 1 3 tunes green and yellow; --near-neg adds every trusted frame with the can
0.15-0.40 m ahead and not in the pusher as a hard negative (early captures with the can 16-26 cm ahead, head-only or
pixel+head); --block-prefix f,q,h makes every series f*/q*/h* its own CV fold; the replay then also runs the live
rule of h7+ (vote = pixel bit and p >= gate, no head-only vote; pixel in 8 of 8 captures without the head) for each
tuned colour, on all episodes of that colour and on the h-series alone.
"""
import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import hexa_overhead_export as ex  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

EP = Path(r"C:\Users\thomas\Projekte\HexaPush\data\episodes\live_fsm")
FIRST = 1796734703          # s5: overhead oracle stable for all four cans
BAD = "1797191009"          # ProveNet's false yellow capture (steps 17-21, can ~30 cm ahead)


def load_frames():
    parts = []
    for f in sorted(glob.glob(str(EP / "live_fsm_live_task*_*.npz"))):
        st = f[-14:-4]
        if int(st) < FIRST:
            continue
        d = np.load(f)
        if "gt_can_in_pusher" not in d.files:
            continue
        p = ex.export_run(f"cip:{st}", None, 150.0, f)
        if not len(p["run"]):
            continue
        p["task"] = np.full(len(p["run"]), int(Path(f).name.split("_task")[1].split("_")[0]))
        parts.append(p)
    keys = ("fov", "per", "head", "pos", "m", "run", "frame", "task", "cip", "cip_m", "safety")
    return {k: np.concatenate([p[k] for p in parts]) for k in keys}


@torch.no_grad()
def latents(E, D):
    out = []
    for i in range(0, len(D["fov"]), 512):
        out.append(E.latent(torch.from_numpy(D["fov"][i:i + 512]), torch.from_numpy(D["per"][i:i + 512]),
                            torch.from_numpy(D["head"][i:i + 512].astype(np.float32))))
    return torch.cat(out)


def fit(H, Y, W, C0, l2, steps=3000, lr=3e-3, seed=0):
    torch.manual_seed(seed)
    C = torch.nn.Linear(hp.LAT, 4)
    C.load_state_dict(C0.state_dict())
    w0 = [q.detach().clone() for q in C.parameters()]
    opt = torch.optim.Adam(C.parameters(), lr=lr)
    g = np.random.default_rng(seed)
    for _ in range(steps):
        i = torch.from_numpy(g.integers(0, len(H), 1024))
        lo = (torch.nn.functional.binary_cross_entropy_with_logits(C(H[i]), Y[i], reduction="none") * W[i]).sum() / W[i].sum()
        lo = lo + l2 * sum(((q - q0) ** 2).sum() for q, q0 in zip(C.parameters(), w0))
        opt.zero_grad()
        lo.backward()
        opt.step()
    return C.eval()


def report(p, D, sel, thrs):
    """p [n] yellow probability on the rows sel of D."""
    cip, cm, pix = D["cip"][sel, 3], D["cip_m"][sel, 3], (D["safety"][sel] >> 2) & 1 == 1
    r = np.linalg.norm(D["pos"][sel, 3], axis=-1)
    pos = cip & cm
    hard = pix & cm & ~cip & (r > 0.22)
    runs = D["run"][sel]
    ev = [u for u in np.unique(runs[pos & pix])]
    out = {"n_pos": int(pos.sum()), "n_hard": int(hard.sum()), "n_events": len(ev)}
    bad = (runs == f"cip:{BAD}") & hard
    for t in thrs:
        q = p >= t
        out[f"{t}"] = {"rec": round(float(q[pos].mean()), 3) if pos.any() else None,
                       "events": int(sum(q[(runs == u) & pos & pix].any() for u in ev)),
                       "hard_fa": round(float(q[hard].mean()), 3) if hard.any() else None,
                       "neg_fa": round(float(q[cm & ~cip].mean()), 4),
                       "bad_max_p": round(float(p[bad].max()), 3) if bad.any() else None}
    return out


def replay_eps(stamps, k=3):
    """Raw episodes (all frames) of colour k for the open-loop replay of the live capture vote."""
    out = {}
    for st in stamps:
        f = glob.glob(str(EP / f"live_fsm_live_task*_{st}.npz"))[0]
        d = np.load(f)
        if "phase" not in d.files or "gt_can_in_pusher" not in d.files:
            continue
        out[st] = {"fov": d["fovea_rgb"], "per": d["periph_rgb"],
                   "head": np.stack([d["head_pan_deg"], d["head_tilt_deg"]], -1).astype(np.float32),
                   "pix": (d["safety_bits"] >> 2) & 1 == 1, "cap": d["phase"] == "capture",
                   "gt": d["gt_can_in_pusher"][:, k].astype(bool) & d["gt_cans_valid"][:, k],
                   "r": np.linalg.norm(np.stack([ex.to_robot(c, q)[k] for c, q in zip(d["gt_cans_xy"], d["gt_robot_xy_yaw"])]), axis=-1)}
    return out


def replay(p, e, gate=0.1, thr=0.5, win=8, need=3):
    """Live rule (robot/live_fsm.py capture_vote): vote = (pixel bit and p >= gate) or p >= thr; captured when >= need
    of the last win capture-phase steps vote. Open loop: the logged frames, as if the robot had walked on."""
    hist, first_gt = [], None
    for t in np.flatnonzero(e["cap"]):
        if e["gt"][t] and first_gt is None:
            first_gt = t
        hist = (hist + [bool((e["pix"][t] and p[t] >= gate) or p[t] >= thr)])[-win:]
        if sum(hist) >= need:
            ok = bool(e["gt"][max(t - 1, 0):t + 2].any())
            return {"t": int(t), "first_gt": None if first_gt is None else int(first_gt),
                    "kind": "ok" if ok else "false" if e["r"][t] > 0.15 else "early"}
    return {"t": None, "first_gt": None if first_gt is None else int(first_gt), "kind": "none"}


def replay_live(p, e, gate=0.1, strong=8, win=8, need=3):
    """Live rule from h7 on (--capture-head-needs-pixel, --capture-pixel-strong 8): vote = pixel bit and p >= gate;
    captured when >= need of the last win capture steps vote, or the pixel bit is set in all `strong` last steps."""
    hist, pix, first_gt = [], [], None
    for t in np.flatnonzero(e["cap"]):
        if e["gt"][t] and first_gt is None:
            first_gt = t
        hist = (hist + [bool(e["pix"][t] and p[t] >= gate)])[-win:]
        pix = (pix + [bool(e["pix"][t])])[-strong:]
        if sum(hist) >= need or (len(pix) == strong and all(pix)):
            ok = bool(e["gt"][max(t - 1, 0):t + 2].any())
            return {"t": int(t), "first_gt": None if first_gt is None else int(first_gt),
                    "kind": "ok" if ok else "false" if e["r"][t] > 0.15 else "early"}
    return {"t": None, "first_gt": None if first_gt is None else int(first_gt), "kind": "none"}


def replay_summary(res):
    kinds = [r["kind"] for r in res.values()]
    dl = [r["t"] - r["first_gt"] for r in res.values() if r["kind"] == "ok" and r["first_gt"] is not None]
    gt_eps = sum(r["first_gt"] is not None for r in res.values())
    return {"eps": len(res), "with_gt": gt_eps, **{k: kinds.count(k) for k in ("ok", "early", "false", "none")},
            "delay_med": float(np.median(dl)) if dl else None, "delay_max": int(max(dl)) if dl else None,
            "bad": res.get(BAD, {}).get("kind")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bases", nargs="+", default=["v14", "v16a"])
    ap.add_argument("--yw", type=float, default=4.0)
    ap.add_argument("--l2", type=float, default=1e-3)
    ap.add_argument("--save", default=None, help="base whose final head is saved as tag <base>cy")
    ap.add_argument("--out", default=None)
    ap.add_argument("--blocks", action="store_true", help="CV folds = set-up blocks f01-f09 (+ 4 random folds of the rest)")
    ap.add_argument("--steps", type=int, default=3000)
    ap.add_argument("--suffix", default="cy", help="tag suffix of the saved head (cy = 2026-12-13 noon, cz = night)")
    ap.add_argument("--cols", nargs="+", type=int, default=[3], help="colours whose hard negatives get weight --yw (1 green, 3 yellow)")
    ap.add_argument("--near-neg", action="store_true", help="also every trusted frame with the can 0.15-0.40 m ahead, not in the pusher")
    ap.add_argument("--block-prefix", default=None, help="comma list of series prefixes, each such series one fold (e.g. f,q,h)")
    a = ap.parse_args()
    torch.set_num_threads(12)
    D = load_frames()
    print("frames", len(D["run"]), "episodes", len(np.unique(D["run"])), "yellow in pusher (trusted)",
          int((D["cip"][:, 3] & D["cip_m"][:, 3]).sum()), flush=True)
    Y = torch.from_numpy(D["cip"].astype(np.float32))
    Wn = D["cip_m"].astype(np.float32)
    for k in a.cols:
        r = np.linalg.norm(D["pos"][:, k], axis=-1)
        hard = ((D["safety"] >> 2) & 1 == 1) & D["cip_m"][:, k] & ~D["cip"][:, k] & (r > 0.22)
        if a.near_neg:
            hard |= D["cip_m"][:, k] & ~D["cip"][:, k] & (r > 0.15) & (r < 0.40) & (D["pos"][:, k, 0] > 0)
        print("colour", k, "positives", int((D["cip"][:, k] & D["cip_m"][:, k]).sum()), "hard negatives", int(hard.sum()), flush=True)
        Wn[:, k] *= np.where(D["cip"][:, k] | hard, a.yw, 1.0)
    W = torch.from_numpy(Wn)
    yel = np.unique(D["run"][np.isin(D["task"], (6, 7))])
    TASKS = {1: (2, 3), 3: (6, 7)}
    if a.block_prefix:
        pre = tuple(a.block_prefix.split(","))
        ser = {u: ex.series_of(u.split(":")[1]) for u in np.unique(D["run"])}
        fb = sorted({v for v in ser.values() if v.startswith(pre)})
        tuned = np.unique(D["run"][np.isin(D["task"], sum((TASKS[k] for k in a.cols), ()))])
        rest = np.random.default_rng(0).permutation([u for u in tuned if not ser[u].startswith(pre)])
        folds = [np.array([u for u in np.unique(D["run"]) if ser[u] == b]) for b in fb] + list(np.array_split(rest, 4))
    elif a.blocks:
        ser = {u: ex.series_of(u.split(":")[1]) for u in np.unique(D["run"])}
        fb = sorted({v for v in ser.values() if v.startswith("f")})
        rest = np.random.default_rng(0).permutation([u for u in yel if not ser[u].startswith("f")])
        folds = [np.array([u for u in np.unique(D["run"]) if ser[u] == b]) for b in fb] + list(np.array_split(rest, 4))
    else:
        folds = np.array_split(np.random.default_rng(0).permutation(yel), 5)
    RK = {k: replay_eps([u.split(":")[1] for u in np.unique(D["run"][np.isin(D["task"], TASKS[k])])], k) for k in a.cols}
    R = RK.get(3) or replay_eps([u.split(":")[1] for u in yel])
    newy = [u for u in yel if ex.series_of(u.split(":")[1]) in ("f04", "f05", "f06", "f07", "f08", "f09")]
    thrs = (0.05, 0.1, 0.2, 0.3, 0.5)
    for base in a.bases:
        ck = torch.load(hp.enc_path(base, 0), map_location="cpu")
        E = hp.Encoder()
        E.load_state_dict(ck["state_dict"])
        E.eval()
        C0 = torch.nn.Linear(hp.LAT, 4)
        C0.load_state_dict(ck["cip_head"])
        H = latents(E, D)
        with torch.no_grad():
            p_old = torch.sigmoid(C0(H)).numpy()
        ysel = np.isin(D["run"], yel)
        row = {"base": base, "yw": a.yw, "l2": a.l2, "old": report(p_old[ysel, 3], D, ysel, thrs)}
        p_cv = np.zeros(len(H), np.float32)
        p_cv_all = np.zeros((len(H), 4), np.float32)
        for fo in folds:
            te = np.isin(D["run"], fo)
            C = fit(H[~te], Y[~te], W[~te], C0, a.l2, steps=a.steps)
            with torch.no_grad():
                p_cv_all[te] = torch.sigmoid(C(H[te])).numpy()
                for u in fo:
                    st = u.split(":")[1]
                    for k, Rk in RK.items():
                        if st in Rk:
                            Rk[st]["p_cv"] = torch.sigmoid(C(latents(E, Rk[st]))).numpy()[:, k]
                    if st in R and 3 not in RK:
                        R[st]["p_cv"] = torch.sigmoid(C(latents(E, R[st]))).numpy()[:, 3]
        p_cv = p_cv_all[:, 3]
        row["cv"] = report(p_cv[ysel], D, ysel, thrs)
        # other colours on the yellow-task episodes (held out): recall / false alarm at 0.5, old vs new
        oth = {}
        for c, nm in enumerate("RGB"):
            pos, neg = ysel & D["cip"][:, c] & D["cip_m"][:, c], ysel & ~D["cip"][:, c] & D["cip_m"][:, c]
            oth[nm] = {"old": [round(float((p_old[pos, c] > .5).mean()), 3) if pos.any() else None, round(float((p_old[neg, c] > .5).mean()), 4)],
                       "cv": [round(float((p_cv_all[pos, c] > .5).mean()), 3) if pos.any() else None, round(float((p_cv_all[neg, c] > .5).mean()), 4)]}
        row["other_on_yellow_eps"] = oth
        nsel = np.isin(D["run"], newy) & D["cip"][:, 3] & D["cip_m"][:, 3]
        row["f04_f09_gt_frames_p>=0.1"] = {"old": round(float((p_old[nsel, 3] >= .1).mean()), 3),
                                           "cv": round(float((p_cv[nsel] >= .1).mean()), 3), "n": int(nsel.sum())}
        with torch.no_grad():
            for e in R.values():
                e["p_old"] = torch.sigmoid(C0(latents(E, e))).numpy()[:, 3]
        for k, Rk in RK.items():
            with torch.no_grad():
                for e in Rk.values():
                    e["p_old"] = torch.sigmoid(C0(latents(E, e))).numpy()[:, k]
            for key in ("p_old", "p_cv"):
                res = {st: replay_live(e[key], e) for st, e in Rk.items() if key in e}
                nm = "GY"[k == 3]
                row[f"live_{nm}_{key[2:]}"] = replay_summary(res)
                row[f"live_{nm}_{key[2:]}_h"] = replay_summary({st: q for st, q in res.items() if ex.series_of(st).startswith("h")})
                row[f"live_{nm}_{key[2:]}_eps"] = {st: [q["kind"], q["t"], q["first_gt"]] for st, q in res.items()}
            pos = D["cip"][:, k] & D["cip_m"][:, k]
            row[f"gt_{'GY'[k == 3]}_p>=0.1"] = {"old": round(float((p_old[pos, k] >= .1).mean()), 3),
                                               "cv": round(float((p_cv_all[pos, k] >= .1).mean()), 3), "n": int(pos.sum())}
        row["blocks"] = a.block_prefix or a.blocks
        row["cols"], row["near_neg"] = a.cols, a.near_neg
        row["steps"] = a.steps
        for gate in (0.1, 0.2):
            for key in ("p_old", "p_cv"):
                res = {st: replay(e[key], e, gate) for st, e in R.items() if key in e}
                row[f"replay_{key[2:]}_gate{gate}"] = replay_summary(res)
                row[f"replay_{key[2:]}_gate{gate}_new"] = replay_summary({st: r for st, r in res.items() if f"cip:{st}" in newy})
                row[f"replay_{key[2:]}_gate{gate}_eps"] = {st: [r["kind"], r["t"], r["first_gt"]] for st, r in res.items()}
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
        if a.save == base:
            C = fit(H, Y, W, C0, a.l2, steps=a.steps)
            ck2 = dict(ck)
            ck2["cip_head"] = C.state_dict()
            ck2["cip_thr"] = float(ck.get("cip_thr", 0.5))
            ck2["cip_tune"] = {"base": base, "yw": a.yw, "l2": a.l2, "frames": int(len(H))}
            torch.save(ck2, hp.enc_path(f"{base}{a.suffix}", 0))
            print("saved", hp.enc_path(f"{base}{a.suffix}", 0), flush=True)


if __name__ == "__main__":
    main()
