"""Before the plan of step 6.3b (action JEPA, PLAN_JEPA_63B.md): what do frozen features tell without any new training? Closed-form ridge probes
only, fitted on the 47 learning runs, read on the 14 runs of "Auswahl". The test runs (from 1798607450) are not touched.

nets    the supervised u48 encoders, the same net with random weights (3 draws), and plain small pictures without a net
rank    effective rank of the latent: exp(entropy) of the normalised singular values (draft 21a) and of their squares; smallest std
P1c     per colour, every can in view with a known place: |log distance| x 100 and bearing error, mean per run (>= 20 cans), then over runs
P1      the same for the nearest can, colour-free, where all four cans are known
P2      turn of one step with the head at rest, from both latents + action; against a table per action and the latent before alone
P3      which colours are in view, AUC, fitted on 5 of the learning runs (10 draws)
room    where the robot stands and looks (overhead camera): how well the latent knows the room

    python scripts/hexa_jepa63_base.py --out results/hexa_jepa63_base.json"""
import argparse, json, sys, time
from pathlib import Path

import numpy as np
import torch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_even_export as X  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

RAW, EP = X.HX / "data" / "raw" / "live_fsm", X.HX / "data" / "episodes" / "live_fsm"
LEARN, TEST0 = 1798401424, 1798607450
LAM = (1e0, 1e1, 1e2, 1e3, 1e4)
wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi
KEYS = ("fov", "per", "head", "pos", "vis", "m", "run", "frame", "robot_abs")


def data(learn=True, select=True):
    st = sorted(int(f.stem[-10:]) for f in RAW.glob("*.npz"))
    with np.load(hp.share_dir() / "real_enc61_u48.npz") as z:
        k = np.isin(z["run"], [str(s) for s in st if s <= LEARN])
        L = {n: z[n][k] for n in KEYS} if learn else None
    Q = []
    for s in st:
        if select and LEARN < s < TEST0:
            _, _, q, _, u = X.one(str(next(RAW.glob(f"*_{s}.npz"))))
            Q.append({**{n: q[n] for n in KEYS if n != "fov"}, "fov": u})
    S = {n: np.concatenate([q[n] for q in Q]) for n in KEYS} if select else None
    for D in (D for D in (L, S) if D is not None):
        D["run"] = D["run"].astype(np.int64); D["head"] = hp.live_head(D["head"])
        act = {r: np.load(next(EP.glob(f"*{r}.npz")))["action_id"] for r in np.unique(D["run"])}
        D["act"] = np.array([act[r][t] for r, t in zip(D["run"], D["frame"])])
        at = {(r, t): i for i, (r, t) in enumerate(zip(D["run"], D["frame"]))}
        D["next"] = np.array([at.get((r, t + 1), -1) for r, t in zip(D["run"], D["frame"])])
        rel = D["pos"][:, :4]
        rc, b = hp.cam_rel(rel, D["head"][:, :1])
        ok = D["vis"][:, :4] & D["m"][:, :4] & (np.abs(b) < 31) & (rc > .08)
        D["rc"], D["b"], D["ok"], D["known"] = rc, np.radians(b), ok, D["m"][:, :4].all(1)
    return L, S


def features(D):
    out = {}
    def enc(E, pre=False):
        with torch.no_grad():
            E.eval(); E.body[-1] = torch.nn.Identity() if pre else torch.nn.Tanh()
            return np.concatenate([E.latent(torch.from_numpy(D["fov"][j:j + 512]), torch.from_numpy(D["per"][j:j + 512]), torch.from_numpy(D["head"][j:j + 512])).numpy() for j in range(0, len(D["fov"]), 512)])
    for n in ("evC@0", "evC@1", "e61G@0"):
        E = hp.Encoder(); E.load_state_dict(torch.load(hp.enc_path(*n.split("@")), map_location="cpu")["state_dict"]); out[n] = enc(E); out[n + " before tanh"] = enc(E, True)
    for s in range(3):
        torch.manual_seed(s); E = hp.Encoder(); E.cam.fill_(1.0); out[f"random{s}"] = enc(E)
    f = D["fov"].astype(np.float32).reshape(-1, 3, 12, 4, 12, 4).mean((3, 5)) / 255
    out["pixels"] = np.c_[f.reshape(len(f), -1), D["per"].reshape(len(f), -1) / 255.].astype(np.float32)          # 12x12 fovea + 16x16 periphery
    return out


def ridge(x, y, run):
    """standardised ridge, lambda by 5 folds over runs -> function"""
    mu, sd, ym = x.mean(0), x.std(0), y.mean(0)
    sd = np.maximum(sd, .05 * np.median(sd)) + 1e-9             # dead latent values must not blow up on a new run (they did: bearing r2 -1260)
    std = lambda a: np.clip((a - mu) / sd, -5, 5).astype(np.float64)
    z, t = std(x), y - ym
    u = np.unique(run); fold = np.searchsorted(u, run) * 7 % 5
    def fit(k, lam):
        g = z[k].T @ z[k]
        return [np.linalg.solve(g + l * np.eye(len(g)), z[k].T @ t[k]) for l in lam]
    err = np.zeros(len(LAM))
    for q in range(5):
        te = fold == q
        if te.any() and (~te).any():
            err += [((z[te] @ w - t[te]) ** 2).sum() for w in fit(~te, LAM)]
    w = fit(slice(None), [LAM[int(err.argmin())]])[0]
    return lambda a: std(a) @ w + ym


def r2(p, y, base):
    return round(float(1 - ((p - y) ** 2).sum() / ((base - y) ** 2).sum()), 3)


def auc(s, y):
    o = np.argsort(np.argsort(s)); n1 = y.sum(); n0 = len(y) - n1
    return float((o[y].sum() - n1 * (n1 - 1) / 2) / (n1 * n0)) if n1 and n0 else np.nan


def near(D):
    r = np.where(D["ok"], D["rc"], 9.); k = r.argmin(1); i = np.flatnonzero(D["known"] & D["ok"].any(1))
    return i, np.c_[np.log(r[i, k[i]]), D["b"][i, k[i]]]


def main():
    a = argparse.ArgumentParser(); a.add_argument("--out", required=True); a = a.parse_args()
    torch.set_num_threads(1); t0 = time.time()
    L, S = data(); print("learn", len(L["run"]), len(np.unique(L["run"])), "select", len(S["run"]), len(np.unique(S["run"])), round(time.time() - t0), "s", flush=True)
    FL, FS = features(L), features(S); res = {}
    iL, yL = near(L); iS, yS = near(S); base = yL.mean(0)
    def pairs(D):
        i = np.flatnonzero((D["next"] >= 0)); j = D["next"][i]
        k = (np.abs(D["head"][i] - D["head"][j]).max(1) < .5); i, j = i[k], j[k]
        return i, j, np.degrees(wrap(D["robot_abs"][j, 2] - D["robot_abs"][i, 2]))[:, None]
    pL, pS = pairs(L), pairs(S); hot = lambda D, i: np.eye(16, dtype=np.float32)[D["act"][i]]
    tab = ridge(hot(L, pL[0]), pL[2], L["run"][pL[0]])(hot(S, pS[0]))
    md = lambda p, y: [round(float(np.median(np.abs(p - y))), 2), round(float(np.quantile(np.abs(p - y), .9)), 2)]
    print("P1 frames", len(iL), len(iS), "P2 pairs", len(pL[0]), len(pS[0]), "P2 table per action, error deg (median, p90)", md(tab, pS[2]), flush=True)
    res["n"] = {"P1": [len(iL), len(iS)], "P2": [len(pL[0]), len(pS[0])], "P2_table": md(tab, pS[2]), "P1_mean": {"dist%": round(100 * float(np.median(np.abs(np.exp(base[0] - yS[:, 0]) - 1))), 1), "bear_deg": round(float(np.degrees(np.abs(base[1] - yS[:, 1])).mean()), 1)}}
    g = np.random.default_rng(0); draws = [g.choice(np.unique(L["run"]), 5, replace=False) for _ in range(10)]
    pose = lambda D: np.c_[D["robot_abs"][:, :2], np.cos(D["robot_abs"][:, 2]), np.sin(D["robot_abs"][:, 2])]
    for n in FL:
        x, z, q = FL[n], FS[n], {}
        if n != "pixels":
            s = np.linalg.svd(z - z.mean(0), compute_uv=False); e = lambda p: round(float(np.exp(-(p / p.sum() * np.log(p / p.sum() + 1e-12)).sum())), 1)
            q["rank_sv"], q["rank_var"], q["std_min"], q["std_med"], q["saturated"] = e(s), e(s ** 2), round(float(z.std(0).min()), 4), round(float(np.median(z.std(0))), 3), round(float((np.abs(z) > .99).mean()), 3)
        p = ridge(x[iL], yL, L["run"][iL])(z[iS])
        q["P1_dist_r2"], q["P1_bear_r2"] = r2(p[:, 0], yS[:, 0], base[0]), r2(p[:, 1], yS[:, 1], base[1])
        q["P1_dist%"], q["P1_bear_deg"] = round(100 * float(np.median(np.abs(np.exp(p[:, 0] - yS[:, 0]) - 1))), 1), round(float(np.degrees(np.abs(p[:, 1] - yS[:, 1])).mean()), 1)
        col, ce = [], []
        for k in range(4):
            u, v = np.flatnonzero(L["ok"][:, k]), np.flatnonzero(S["ok"][:, k])
            yl, ys = np.c_[np.log(L["rc"][u, k]), L["b"][u, k]], np.c_[np.log(S["rc"][v, k]), S["b"][v, k]]
            c = ridge(x[u], yl, L["run"][u])(z[v]); ce.append(np.c_[S["run"][v], np.abs(c - ys)]); col.append([len(v), r2(c[:, 0], ys[:, 0], yl[:, 0].mean()), r2(c[:, 1], ys[:, 1], yl[:, 1].mean())])
        q["P1_by_colour_n_dist_bear"] = col
        ce = np.concatenate(ce); per = np.array([ce[ce[:, 0] == u, 1:].mean(0) for u in np.unique(ce[:, 0]) if (ce[:, 0] == u).sum() >= 20])
        q["P1c_runs"], q["P1c_dist"], q["P1c_bear_deg"], q["P1c_run"] = len(per), round(100 * float(per[:, 0].mean()), 1), round(float(np.degrees(per[:, 1].mean())), 1), np.round(100 * per[:, 0], 1).tolist()
        q["P1_colours_r2"] = [round(float(np.mean([c[d] for c in col])), 3) for d in (1, 2)]
        i, j, y = pL; u, v, w = pS
        if n != "pixels":
            q["P2_both"] = md(ridge(np.c_[x[i], x[j], hot(L, i)], y, L["run"][i])(np.c_[z[u], z[v], hot(S, u)]), w)
            f = ridge(np.c_[x[i], x[j]], y, L["run"][i])(np.c_[z[u], z[v]]); q["P2_pictures_only"] = [r2(f, w, y.mean(0))] + md(f, w)
            q["P2_before"] = md(ridge(np.c_[x[i], hot(L, i)], y, L["run"][i])(np.c_[z[u], hot(S, u)]), w)
        A = []
        for d in draws + [np.unique(L["run"])]:
            k = np.isin(L["run"], d) & L["known"]
            o = ridge(x[k], L["ok"][k].astype(float), L["run"][k])(z[S["known"]]); A.append(np.nanmean([auc(o[:, c], S["ok"][S["known"], c]) for c in range(4)]))
        q["P3_auc_5runs"], q["P3_auc_all"] = [round(float(np.mean(A[:10])), 3), round(float(np.std(A[:10])), 3)], round(float(A[10]), 3)
        P, Y = ridge(x, pose(L), L["run"])(z), pose(S); q["room_xy_r2"], q["room_yaw_r2"] = r2(P[:, :2], Y[:, :2], pose(L)[:, :2].mean(0)), r2(P[:, 2:], Y[:, 2:], pose(L)[:, 2:].mean(0))
        res[n] = q; q["P1_run"] = {int(u): round(100 * float(np.mean(np.abs(p[S["run"][iS] == u, 0] - yS[S["run"][iS] == u, 0]))), 1) for u in np.unique(S["run"][iS])}
        print(n, json.dumps(q), round(time.time() - t0), "s", flush=True)
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
