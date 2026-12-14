"""Colour-feature pusher head for yellow: logistic regression on colour histograms of the lower fovea, no encoder.

Why (2026-12-14): the linear pusher head on the encoder latent (v16acz) votes for yellow in the latin square only on a
few frames even with yellow filling the bottom of the fovea (task6_1797230995, corner with a shelf behind): it seems to
depend on the background. Here the input is only colour: for three regions of the 48x48 fovea (rows 36-48 full width,
rows 36-48 centre third, rows 24-36 full width) the share of saturated pixels per hue bin (12 bins), the share of grey
pixels and the mean brightness = 42 features, standardised, logistic regression with class weights.

Train: all live_fsm episodes from s5 on (overhead label gt_can_in_pusher, yellow) except the test series; test: the
series given (default q01-q04, the latin square, never seen). Reported for v16acz and the colour head on the test
frames: share of GT yellow-in-pusher frames with p >= thr, false alarms on hard negatives (pixel bit set, yellow
trusted, > 0.22 m) and all negatives, and the open-loop replay of the live vote (robot/live_fsm.py capture_vote).

    python scripts/hexa_cip_color.py [--test q01,q02,q03,q04] [--out results/hexa_cip_color.jsonl] [--save]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import hexa_cip_tune as ct  # noqa: E402
import hexa_overhead_export as ex  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

REGIONS = ((slice(36, 48), slice(0, 48)), (slice(36, 48), slice(16, 32)), (slice(24, 36), slice(0, 48)))


def colour_features(fov):
    """fov [N,3,48,48] uint8 -> [N,42] float32."""
    x = fov.astype(np.float32) / 255.0
    r, g, b = x[:, 0], x[:, 1], x[:, 2]
    mx, mn = x.max(1), x.min(1)
    d = mx - mn + 1e-6
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    s = d / (mx + 1e-6)
    sat = (s >= 0.35) & (mx >= 0.25)
    hb = np.minimum((h * 12).astype(int), 11)
    out = []
    for rs, cs in REGIONS:
        hh, ss, vv = hb[:, rs, cs].reshape(len(x), -1), sat[:, rs, cs].reshape(len(x), -1), mx[:, rs, cs].reshape(len(x), -1)
        n = hh.shape[1]
        out += [((hh == k) & ss).sum(1) / n for k in range(12)]
        out += [(~ss).sum(1) / n, vv.mean(1)]
    return np.stack(out, 1).astype(np.float32)


def fit_logreg(X, y, w, steps=4000, l2=1e-3, seed=0):
    torch.manual_seed(seed)
    mu, sd = X.mean(0), X.std(0) + 1e-6
    Xt, yt, wt = torch.from_numpy((X - mu) / sd), torch.from_numpy(y.astype(np.float32)), torch.from_numpy(w.astype(np.float32))
    lin = torch.nn.Linear(X.shape[1], 1)
    opt = torch.optim.Adam(lin.parameters(), lr=1e-2)
    for _ in range(steps):
        lo = (torch.nn.functional.binary_cross_entropy_with_logits(lin(Xt)[:, 0], yt, reduction="none") * wt).sum() / wt.sum()
        lo = lo + l2 * (lin.weight ** 2).sum()
        opt.zero_grad()
        lo.backward()
        opt.step()
    W, b = lin.weight.detach().numpy()[0], float(lin.bias.detach())
    return {"mu": mu, "sd": sd, "w": W, "b": b}


def predict(m, X):
    return 1.0 / (1.0 + np.exp(-(((X - m["mu"]) / m["sd"]) @ m["w"] + m["b"])))


def frame_report(p, D, sel, thrs):
    cip, cm, pix = D["cip"][sel, 3], D["cip_m"][sel, 3], (D["safety"][sel] >> 2) & 1 == 1
    r = np.linalg.norm(D["pos"][sel, 3], axis=-1)
    pos, hard, neg = cip & cm, pix & cm & ~cip & (r > 0.22), cm & ~cip
    return {"n_pos": int(pos.sum()), "n_hard": int(hard.sum()),
            **{str(t): {"rec": round(float((p[pos] >= t).mean()), 3) if pos.any() else None,
                        "hard_fa": round(float((p[hard] >= t).mean()), 3) if hard.any() else None,
                        "neg_fa": round(float((p[neg] >= t).mean()), 4)} for t in thrs}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", default="q01,q02,q03,q04")
    ap.add_argument("--yw", type=float, default=4.0)
    ap.add_argument("--l2", type=float, default=1e-3)
    ap.add_argument("--out", default=None)
    ap.add_argument("--save", action="store_true", help="fit on all episodes and write results/hexa_cip_color_head.json")
    a = ap.parse_args()
    torch.set_num_threads(8)
    D = ct.load_frames()
    ser = np.array([ex.series_of(u.split(":")[1]) for u in D["run"]])
    te = np.isin(ser, a.test.split(","))
    X = colour_features(D["fov"])
    y = D["cip"][:, 3] & D["cip_m"][:, 3]
    r = np.linalg.norm(D["pos"][:, 3], axis=-1)
    hard = ((D["safety"] >> 2) & 1 == 1) & D["cip_m"][:, 3] & ~D["cip"][:, 3] & (r > 0.22)
    w = D["cip_m"][:, 3].astype(np.float32) * np.where(y | hard, a.yw, 1.0)
    m = fit_logreg(X[~te], y[~te], w[~te], l2=a.l2)
    p_col = predict(m, X)
    ck = torch.load(hp.enc_path("v16acz", 0), map_location="cpu")
    E = hp.Encoder()
    E.load_state_dict(ck["state_dict"])
    E.eval()
    C = torch.nn.Linear(hp.LAT, 4)
    C.load_state_dict(ck["cip_head"])
    with torch.no_grad():
        p_acz = torch.sigmoid(C(ct.latents(E, {k: D[k][te] for k in ("fov", "per", "head")}))).numpy()[:, 3]
    thrs = (0.1, 0.3, 0.5, 0.7)
    row = {"test": a.test, "yw": a.yw, "l2": a.l2, "train_frames": int((~te).sum()), "test_frames": int(te.sum()),
           "v16acz": frame_report(p_acz, D, te, thrs), "colour": frame_report(p_col[te], D, te, thrs),
           "colour_train": frame_report(p_col[~te], D, ~te, thrs)}
    yel = [u for u in np.unique(D["run"]) if D["task"][D["run"] == u][0] in (6, 7)]
    R = ct.replay_eps([u.split(":")[1] for u in yel])
    for st, e in R.items():
        e["p_col"] = predict(m, colour_features(e["fov"]))
        with torch.no_grad():
            e["p_acz"] = torch.sigmoid(C(ct.latents(E, e))).numpy()[:, 3]
    tst = {st for st in R if ex.series_of(st) in a.test.split(",")}
    for name, key, gate, thr in (("v16acz_g0.1", "p_acz", 0.1, 0.5), ("colour_g0.5", "p_col", 0.5, 2.0),
                                 ("colour_g0.3", "p_col", 0.3, 2.0), ("colour_or_g0.5", "p_col", 0.5, 0.9)):
        res = {st: ct.replay(e[key], e, gate, thr) for st, e in R.items()}
        row[f"replay_{name}_test"] = {st: [r_["kind"], r_["t"], r_["first_gt"]] for st, r_ in res.items() if st in tst}
        row[f"replay_{name}_train"] = ct.replay_summary({st: r_ for st, r_ in res.items() if st not in tst})
    print(json.dumps(row), flush=True)
    if a.out:
        with open(a.out, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    if a.save:
        m = fit_logreg(X, y, w, l2=a.l2)
        json.dump({"features": "hexa_cip_color.colour_features (fovea uint8 [3,48,48])", "yw": a.yw, "l2": a.l2,
                   **{k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in m.items()}},
                  open(ROOT / "results" / "hexa_cip_color_head.json", "w"), indent=1)


if __name__ == "__main__":
    main()
