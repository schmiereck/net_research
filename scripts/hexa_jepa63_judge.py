"""Step 6.3b, stage A: the five rules of PLAN_JEPA_63B.md. Written before a trained net was read. Local only, scores only.

    python scripts/hexa_jepa63_judge.py pictures --part 0/3     test pictures of a third of the runs -> cache (numbers and 48x48 cuts, local)
    python scripts/hexa_jepa63_judge.py select                  collapse alarm on "Auswahl"
    python scripts/hexa_jepa63_judge.py --final --out results/hexa_jepa63_judge.json     once, at the end

Main number: |ln(estimated / true)| x 100 of the can's distance, linear probe per colour on frozen features, fitted on the 47 learning runs;
mean per run (from 20 cans), then over the runs, then over the seeds. What counts of a JEPA net is its teacher."""
import argparse, json, sys
from pathlib import Path

import numpy as np
import torch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_even_export as X, hexa_goal_bg_test as G, hexa_jepa63_base as B, hexa_jepa63_export as XP  # noqa: E402
from netresearch import hexa_jepa as J, hexa_percept as hp  # noqa: E402

CACHE = X.HX / "data" / "jepa63_test"                               # untracked (HexaPush/data)
EVEN = np.meshgrid((np.arange(48) + .5) * 640 / 48, (np.arange(48) + .5) * 480 / 48)
SEEDS, MIN = (0, 1, 2), 20


def test_runs():
    return [s for s in sorted(int(f.stem[-10:]) for f in B.RAW.glob("*.npz")) if s >= B.TEST0][:38]      # 30 of the draft + 8 of 2027-01-02


def pictures(part):
    k, n = map(int, part.split("/")); CACHE.mkdir(exist_ok=True)
    for s in test_runs()[k::n]:
        _, _, q, _, u = X.one(str(next(B.RAW.glob(f"*_{s}.npz"))))
        np.savez(CACHE / f"{s}.npz", fov=u, **{m: q[m] for m in B.KEYS if m != "fov"})
        print(s, len(u), flush=True)


def prepare(D):
    """labels as in hexa_jepa63_base, pairs with the movement"""
    D["run"] = D["run"].astype(np.int64); D["head"] = hp.live_head(D["head"])
    rc, b = hp.cam_rel(D["pos"][:, :4], D["head"][:, :1])
    D["ok"] = D["vis"][:, :4] & D["m"][:, :4] & (np.abs(b) < 31) & (rc > .08)
    D["rc"], D["b"], D["known"] = rc, np.radians(b), D["m"][:, :4].all(1)
    files = {f.stem[-10:]: str(f) for f in B.EP.glob("*.npz")}
    D["i"], D["j"], D["u"] = XP.pairs(D["run"].astype(str), D["frame"], D["head"], files)
    return D


def test():
    Q = [np.load(CACHE / f"{s}.npz") for s in test_runs()]
    return prepare({k: np.concatenate([q[k] for q in Q]) for k in B.KEYS})


@torch.no_grad()
def latent(E, D, fov=None, per=None):
    f, p = D["fov"] if fov is None else fov, D["per"] if per is None else per
    return np.concatenate([E.latent(torch.from_numpy(f[k:k + 512]), torch.from_numpy(p[k:k + 512]), torch.from_numpy(D["head"][k:k + 512])).numpy() for k in range(0, len(f), 512)])


def net(name):
    """'J1_s0' (teacher), 'evC@0', 'random0' -> encoder"""
    if name.startswith("random"):
        torch.manual_seed(int(name[6:])); E = hp.Encoder(); E.cam.fill_(1.0); return E.eval()
    if "@" in name:
        E = hp.Encoder(); E.load_state_dict(torch.load(hp.enc_path(*name.split("@")), map_location="cpu")["state_dict"]); return E.eval()
    E = J.encoder(); E.load_state_dict(torch.load(J.path(*name.split("_s")), map_location="cpu", weights_only=False)["teacher"]); return E.eval()


def small(D, fov=None, per=None):
    f, p = D["fov"] if fov is None else fov, D["per"] if per is None else per
    return np.c_[f.astype(np.float32).reshape(-1, 3, 12, 4, 12, 4).mean((3, 5)).reshape(len(f), -1) / 255, p.reshape(len(p), -1) / 255.].astype(np.float32)


def probes(x, L):
    return [B.ridge(x[k], np.c_[np.log(L["rc"][k, c]), L["b"][k, c]], L["run"][k]) for c in range(4) for k in [np.flatnonzero(L["ok"][:, c])]]


def errors(W, z, D):
    """-> {run: (distance error x 100, bearing error deg)}"""
    e = []
    for c in range(4):
        k = np.flatnonzero(D["ok"][:, c])
        e.append(np.c_[D["run"][k], np.abs(W[c](z[k]) - np.c_[np.log(D["rc"][k, c]), D["b"][k, c]])])
    e = np.concatenate(e)
    return {int(r): (100 * e[e[:, 0] == r, 1].mean(), np.degrees(e[e[:, 0] == r, 2].mean())) for r in np.unique(e[:, 0]) if (e[:, 0] == r).sum() >= MIN}


@torch.no_grad()
def action_use(name, D):
    """error of the predicted next latent: right movement, movement of another step, no change at all"""
    ck = torch.load(J.path(*name.split("_s")), map_location="cpu", weights_only=False)
    S = J.encoder(); S.load_state_dict(ck["student"]); S.eval(); Q = J.Predictor(); Q.load_state_dict(ck["predictor"])
    z, y = torch.from_numpy(latent(S, D)), torch.from_numpy(latent(net(name), D)); i, j, u = D["i"], D["j"], torch.from_numpy(D["u"])
    if "blind" in name:
        u = torch.zeros_like(u)
    mix = np.random.default_rng(0).permutation(len(i)); e = lambda p: float((p - y[j]).pow(2).mean())
    return {"right": round(e(Q(z[i], u)), 4), "swapped": round(e(Q(z[i], u[mix])), 4), "no_change": round(e(y[i]), 4)}


def other_room(D):
    """everything behind the table replaced by the background of another picture"""
    lab = lambda uv: np.stack([G.label_cells(uv, p[4], p[5], h[0], h[1]) for p, h in zip(D["pos"], D["head"])])
    Mu, Mp = lab(EVEN), lab(G.cell_centres()[1]); q = np.random.default_rng(0).permutation(len(Mu))
    return (G.perturb(D["fov"], Mu, "other", np.random.default_rng(1), D["fov"][q], Mu[q]),
            G.perturb(D["per"], Mp, "other", np.random.default_rng(1), D["per"][q], Mp[q]), round(float((Mu == G.BG).mean()), 3))


def flip(d, n=50000):
    """one-sided sign-flip test over runs: chance of a mean at least this large if the sign were arbitrary"""
    d = np.asarray(d, float); g = np.random.default_rng(0)
    return float(((g.choice([-1., 1.], (n, len(d))) * d).mean(1) >= d.mean() - 1e-12).mean())


def final(a):
    torch.set_num_threads(2)
    L, _ = B.data(select=False); D = test(); F = other_room(D)
    N = {"J1": [f"J1_s{s}" for s in SEEDS], "J1blind": [f"J1blind_s{s}" for s in SEEDS], "J0": ["evC@0", "evC@1"], "untrained": [f"random{s}" for s in SEEDS], "small": ["small"]}
    R, out = {}, {"runs": len(test_runs()), "frames": len(D["run"]), "pairs": len(D["i"]), "background_share": F[2], "nets": {}}
    Y = lambda Q: np.c_[np.cos(Q["robot_abs"][:, 2]), np.sin(Q["robot_abs"][:, 2])]
    for grp, names in N.items():
        for n in names:
            E = None if n == "small" else net(n)
            x, z, r = (small(L), small(D), small(D, F[0], F[1])) if E is None else (latent(E, L), latent(E, D), latent(E, D, F[0], F[1]))
            W = probes(x, L); e, o = errors(W, z, D), errors(W, r, D); R[n] = {k: v[0] for k, v in e.items()}
            q = {"dist": round(float(np.mean([v[0] for v in e.values()])), 2), "bear_deg": round(float(np.mean([v[1] for v in e.values()])), 2), "dist_other_room": round(float(np.mean([v[0] for v in o.values()])), 2),
                 "rank": None if E is None else round(J.rank(z), 1), "gaze_r2": B.r2(B.ridge(x, Y(L), L["run"])(z), Y(D), Y(L).mean(0)), "per_run": {k: round(v[0], 1) for k, v in e.items()}}
            A, g = [], np.random.default_rng(0)
            for _ in range(10):
                k = np.isin(L["run"], g.choice(np.unique(L["run"]), 5, replace=False)) & L["known"]; p = B.ridge(x[k], L["ok"][k].astype(float), L["run"][k])(z[D["known"]])
                A.append(np.nanmean([B.auc(p[:, c], D["ok"][D["known"], c]) for c in range(4)]))
            q["visible_auc_5runs"] = round(float(np.mean(A)), 3)
            if grp.startswith("J1"):
                q["action"] = action_use(n, D)
            out["nets"][n] = q; print(n, json.dumps({k: v for k, v in q.items() if k != "per_run"}), flush=True)
    runs = sorted(R["J1_s0"]); mean = lambda g: np.array([np.mean([R[n][k] for n in N[g]]) for k in runs]); M = {g: mean(g) for g in N}
    room = {g: float(np.mean([out["nets"][n]["dist_other_room"] - out["nets"][n]["dist"] for n in N[g]])) for g in N}
    d, half = M["J1blind"] - M["J1"], (M["untrained"].mean() + M["J0"].mean()) / 2; act = [out["nets"][n]["action"] for n in N["J1"]]
    out["main"] = {g: round(float(v.mean()), 2) for g, v in M.items()} | {"runs_used": len(runs), "half_way": round(float(half), 2), "blind_minus_J1": round(float(d.mean()), 2), "p": flip(d), "sd_over_runs": round(float(d.std(ddof=1)), 2),
                   "new_8_runs": {g: round(float(np.mean([x for x, r in zip(v, runs) if r >= 1798878000])), 2) for g, v in M.items()}, "room_rise": {g: round(v, 2) for g, v in room.items()}}
    out["rules"] = {"1_no_collapse": all(out["nets"][n]["rank"] >= 10 for n in N["J1"]),
                    "2_action_used": all(q["right"] <= .9 * q["swapped"] and q["right"] < q["no_change"] for q in act),
                    "3_action_helps": bool(d.mean() >= 2 and out["main"]["p"] < .05),
                    "4_learned_enough": bool(M["J1"].mean() <= half and M["J1"].mean() < M["small"].mean()),
                    "5_room": bool(room["J1"] <= room["J0"] + 3)}
    out["stage_A"] = all(out["rules"].values())
    print(json.dumps({"main": out["main"], "rules": out["rules"], "stage_A": out["stage_A"]}, indent=1))
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", nargs="?", choices=["pictures", "select"]); ap.add_argument("--part", default="0/1")
    ap.add_argument("--final", action="store_true"); ap.add_argument("--out", default="")
    a = ap.parse_args()
    if a.cmd == "pictures":
        pictures(a.part)
    elif a.cmd == "select":
        _, S = B.data(learn=False)
        print({f"{arm}_s{s}": round(J.rank(latent(net(f"{arm}_s{s}"), S)), 1) for arm in ("J1", "J1blind") for s in SEEDS})
    elif a.final and a.out:
        final(a)
    else:
        raise SystemExit("the test runs are judged once, at the end: --final --out FILE")


if __name__ == "__main__":
    main()
