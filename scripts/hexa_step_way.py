"""How exactly can the way of one step be read from two successive stored latents, action and turn? (HighLevel 2026-12-29; closed-form
probes only, no net trained). Way = displacement of the robot's middle, in the robot frame at half the turn; truth = simulator / overhead camera.
Predictions, each held out by run (5 folds) or carried over between simulator and live:
  today    0.9 x the commanded way (GyroPose.way), without its two rail rules
  table    mean way per action, with and without a can in the pusher
  before   ridge on the latent BEFORE the step (says where the robot is, not how it moved) + action, can, turn
  ridge    the same + the latent after the step
  kernel   as ridge, with 1500 random Fourier features of the latents (non-linear, still one linear solve)
The turn stands for the gyro: true turn + 0.5 deg noise. The can flag is the truth. Latents: v18c@1.
    python scripts/hexa_step_way.py --out results/hexa_step_way.json"""
import argparse, glob, json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_turn_diag as D  # noqa: E402
import hexa_rail_probe as R  # noqa: E402

TABLE = {1: 35., 2: -33., 5: 24., 6: 24.}                       # commanded way, mm (HexaPush MOTION_TRAIN)
GROUPS = {"forward": (1, 5, 6), "back": (2,), "turn": (3, 4, 7, 8)}
KINDS = ("today", "table", "before", "ridge", "kernel")
wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi
sd68 = lambda x: float((np.quantile(x, .84) - np.quantile(x, .16)) / 2)


def load(src):
    """src: [(episode, cache name, group for the folds)] -> arrays over steps t -> t+1"""
    rows, X0, X1, rng = [], [], [], np.random.default_rng(0)
    for run, (st, key, grp) in enumerate(src):
        f = R.CDIR / f"{key}.npz"
        if not f.exists():
            continue
        e = D.load(st)
        if "gt_valid" not in e:
            continue
        ok, g, can = D.ok_steps(e), e["gt_robot_xy_yaw"].astype(float), D.in_pusher(e)
        with np.load(f) as z:
            lat = z["latent"].astype(np.float32)
        t = np.where(ok[:-1] & ok[1:] & (np.abs(e["amount_cycles"][:-1] - 1) < .01) & (np.abs(e["head_pan_deg"][:-1]) < 7.5) & (np.abs(e["head_pan_deg"][1:]) < 7.5))[0]
        if not len(t):
            continue
        d, turn = 1000 * (g[t + 1, :2] - g[t, :2]), wrap(g[t + 1, 2] - g[t, 2]); th = g[t, 2] + turn / 2; c, s = np.cos(th), np.sin(th)
        rows.append(np.c_[np.full(len(t), run), t, e["action_id"][t], can[t], c * d[:, 0] + s * d[:, 1], -s * d[:, 0] + c * d[:, 1], th, turn + np.radians(rng.normal(0, .5, len(t))), np.full(len(t), grp)])
        X0.append(lat[t]); X1.append(lat[t + 1])
    A = np.concatenate(rows)
    return {"run": A[:, 0].astype(int), "t": A[:, 1].astype(int), "act": A[:, 2].astype(int), "can": A[:, 3] > 0, "way": A[:, 4:6], "th": A[:, 6], "turn": A[:, 7], "grp": A[:, 8].astype(int), "x0": np.concatenate(X0), "x1": np.concatenate(X1)}


def fit_predict(S, tr, T, te):
    """-> {kind: [n, 2] mm} for the steps te of T, fitted on the steps tr of S"""
    out = {k: np.zeros((len(te), 2)) for k in KINDS}
    for acts in GROUPS.values():
        i, j = tr[np.isin(S["act"][tr], acts)], np.where(np.isin(T["act"][te], acts))[0]
        if not len(j) or len(i) < 50:
            continue
        q, Y = te[j], S["way"][i]
        base = lambda Z, k: np.c_[np.stack([(Z["act"][k] == a) & (Z["can"][k] == c) for a in acts for c in (False, True)], 1).astype(np.float32), Z["turn"][k] * 3, Z["turn"][k] * 3 * Z["can"][k]]
        for a in acts:
            m = T["act"][q] == a
            out["today"][j[m], 0] = .9 * TABLE.get(a, 0.)
            for c in (False, True):
                p, r = m & (T["can"][q] == c), (S["act"][i] == a) & (S["can"][i] == c)
                if p.any():
                    out["table"][j[p]] = Y[r if r.sum() >= 30 else S["act"][i] == a].mean(0) if (S["act"][i] == a).any() else 0
        mu, sd = S["x0"][i].mean(0), S["x0"][i].std(0) + 1e-3
        L = lambda Z, k: ((Z["x0"][k] - mu) / sd, (Z["x1"][k] - mu) / sd)
        a0, a1 = L(S, i); b0, b1 = L(T, q)
        rng = np.random.default_rng(1); W = np.concatenate([rng.normal(0, .035, (128, 1500)), rng.normal(0, .10, (128, 1500))]).astype(np.float32); ph = rng.uniform(0, 2 * np.pi, 1500).astype(np.float32)
        rff = lambda u, v: np.cos(np.c_[u, v - u] @ W + ph) * 1.4
        for kind, F, G, lam in (("before", a0, b0, 300.), ("ridge", np.c_[a0, a1 - a0], np.c_[b0, b1 - b0], 300.), ("kernel", np.c_[a0, a1 - a0, rff(a0, a1)], np.c_[b0, b1 - b0, rff(b0, b1)], 300.)):
            F, G = np.c_[base(S, i), F].astype(np.float64), np.c_[base(T, q), G].astype(np.float64)
            n = base(S, i[:1]).shape[1]; reg = np.r_[np.full(n, 1.), np.full(F.shape[1] - n, lam)]
            m0 = Y.mean(0)
            out[kind][j] = G @ np.linalg.solve(F.T @ F + np.diag(reg), F.T @ (Y - m0)) + m0
    return out


def auc(score, pos):
    r = np.argsort(np.argsort(score)) + 1.
    n, p = len(pos), pos.sum()
    return float((r[pos].sum() - p * (p + 1) / 2) / (p * (n - p)))


def report(T, P):
    res, walk = {}, np.isin(T["act"], (1, 2, 3, 4, 5, 6, 7, 8))
    for can in (True, False):
        c = "can" if can else "no_can"
        for g, acts in GROUPS.items():
            m = np.isin(T["act"], acts) & (T["can"] == can)
            res[f"step/{g}/{c}"] = {"n": int(m.sum()), "runs": len(set(T["run"][m])), "true_way": [round(float(v), 1) for v in np.quantile(T["way"][m, 0], (.25, .5, .75))],
                **{k: {"fixed": round(float((P[k][m, 0] - T["way"][m, 0]).mean()), 1), "sd": round(float((P[k][m, 0] - T["way"][m, 0]).std()), 1), "sd68": round(sd68(P[k][m, 0] - T["way"][m, 0]), 1), "side_sd": round(float((P[k][m, 1] - T["way"][m, 1]).std()), 1)} for k in KINDS}}
        m = np.isin(T["act"], (1, 5, 6)) & (T["can"] == can); still = np.hypot(*T["way"][m].T) < 10
        if still.sum() >= 20:
            r = {"steps": int(m.sum()), "under_10mm": int(still.sum()), "runs_with": len(set(T["run"][m][still]))}
            for k in KINDS[1:]:
                s = -P[k][m, 0]; thr = np.quantile(s[~still], .95)
                r[k] = {"auc": round(auc(s, still), 3), "found%_at_5%_false": round(100 * float((s[still] > thr).mean()))}
            res[f"standstill/{c}"] = r
    th = T["th"]; E = {k: np.where(walk[:, None], P[k] - T["way"], -T["way"]) for k in KINDS}
    E = {k: np.c_[np.cos(th) * v[:, 0] - np.sin(th) * v[:, 1], np.sin(th) * v[:, 0] + np.cos(th) * v[:, 1]] for k, v in E.items()}
    cut = np.r_[0, np.where((np.diff(T["run"]) != 0) | (np.diff(T["t"]) != 1))[0] + 1, len(th)]
    for n in (1, 10, 30):
        W = [(a, a + n) for s, e in zip(cut, cut[1:]) for a in range(s, e - n + 1, max(1, n // 5)) if walk[a:a + n].mean() >= .8]
        for can in (True, False):
            w = [x for x in W if (T["can"][x[0]:x[1]].mean() >= .8 if can else T["can"][x[0]:x[1]].mean() <= .2)]
            if len(w) >= 30:
                res[f"growth/{n}/{'can' if can else 'no_can'}"] = {"windows": len(w), "runs": len({int(T['run'][a]) for a, _ in w}), **{k: [round(float(v), 1) for v in np.quantile([np.hypot(*E[k][a:b].sum(0)) / 10 for a, b in w], (.5, .9))] for k in KINDS}}
    m = np.isin(T["act"], (1, 5, 6)); at = {(r, t): i for i, (r, t) in enumerate(zip(T["run"], T["t"])) if m[i]}
    for n in (1, 5):
        p = np.array([(i, at[(r, t + n)]) for (r, t), i in at.items() if (r, t + n) in at])
        res[f"correlation_forward_after_{n}"] = {k: round(float(np.corrcoef((P[k] - T["way"])[p[:, 0], 0], (P[k] - T["way"])[p[:, 1], 0])[0, 1]), 2) for k in KINDS}
    return res


def folds(S, n=5):
    P = {k: np.zeros((len(S["act"]), 2)) for k in KINDS}
    f = np.random.default_rng(0).permutation(S["grp"].max() + 1)[S["grp"]] % n
    for i in range(n):
        for k, v in fit_predict(S, np.where(f != i)[0], S, np.where(f == i)[0]).items():
            P[k][f == i] = v
    return P


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/hexa_step_way.json")
    a = ap.parse_args()
    s_tr, s_va, _, _, _ = R.L.stack_episodes(push=False, live2=True, headlook=True, live_all=True)
    sim = [f for f in s_tr + s_va if "e3a_stack_sim" in f]
    live = [Path(f).stem.split("_")[-1] for f in sorted(glob.glob(D.EP))]
    seed = lambda f: int(np.load(f)["scene_seed"])
    S = load([(f, Path(f).stem, seed(f)) for f in sim]); V = load([(s, s, i) for i, s in enumerate(live)])
    print("steps sim", len(S["act"]), "live", len(V["act"]), "runs", len(set(S["run"])), len(set(V["run"])), flush=True)
    al = lambda Z: np.arange(len(Z["act"]))
    out = {}
    for name, T, P in (("sim (other scenes)", S, lambda: folds(S)), ("live (other runs)", V, lambda: folds(V)), ("sim->live", V, lambda: fit_predict(S, al(S), V, al(V))), ("live->sim", S, lambda: fit_predict(V, al(V), S, al(S)))):
        out[name] = report(T, P())
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
        print("##", name, flush=True)
        for k, v in out[name].items():
            print("  ", k, json.dumps(v), flush=True)


if __name__ == "__main__":
    main()
