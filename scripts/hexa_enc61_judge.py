"""Step 6.1: choice and judgement of the new picture net, written BEFORE any of the new nets was scored (PLAN_ENCODER_61.md). Local, scores only.

  select   on vd16 only: seed of arm G = highest mean of "near right" and "middle right"; within 1 point the smaller bearing error (both_all)
  heads    on vd16 only: the two bearing heads on the chosen net: smaller mean |error| over the sightings with and without a can (mean of the
           two); then, with a can in the pusher, factor = least squares of truth on reading and error = slope of reading on truth, each with
           a 95 % span over the runs; b1@0 on the same runs next to it
  final    rules 2 to 5 on the 30 test runs, ONCE, needs --final (rule 1: hexa_near_goal.py --set pruefen --final)

Sightings of a goal for heads and rule 4: both nets report it (p > 0.5), head within 7.5 deg of straight, truth within 1.1 m; gross errors stay in. With a can
in the pusher the reading is multiplied by the head's own factor (b1@0: 1.27), as on the robot.
Rule 3  per colour near and middle together at most 3 points worse; bear/dist both_all, both_far, both_close at most 5 % worse; steps with a colour
        reported > 25 cm from its can at most 0.5 points more, per colour
Rule 4  mean |error| with and without a can at most 0.3 deg above b1@0; goal B more than 8 deg to the right, with a can: median over the runs (of
        the median signed error) at most 2.5 deg either way
Rule 5  a  net, goals 0.20-0.50 m, pictures changed as in hexa_even_bg: other room: distance shifts at most 0.5 cm and bearing 1 deg more than v18c@1;
           grey and noise: 1 cm and 1.5 deg more; board covered: goal unseen in at least 80 %
        b  bearing head, goals 0.3-1.1 m, +-25 deg: mean |error| with another room or grey at most 0.5 deg, with noise 1 deg above b1@0; with
           ONLY the room left r2 <= 0.10 and |slope| <= 0.2 (the room must not give the direction away)

    python scripts/hexa_enc61_judge.py select --nets e61G@0 e61G@1 e61G@2 e61F@0 e61F@1 e61F@2
    python scripts/hexa_enc61_judge.py heads --net e61G@0 --heads b61@0 b61@1
    python scripts/hexa_enc61_judge.py final --final --net e61G@0 --head b61@0 --factor 1.1 --more e61F@0"""
import argparse, glob, json, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_bearing_head_eval as HE, hexa_enc61_base as EB, hexa_even_bg as BG, hexa_goal_bg_test as G, hexa_near_color as N  # noqa: E402
from netresearch import hexa_bearing as BH, hexa_percept as hp  # noqa: E402

S, R, REF, REFHEAD, REFFACTOR = N.S, N.R, "v18c@1", "b1@0", 1.27
EVEN = np.meshgrid((np.arange(48) + .5) * 640 / 48, (np.arange(48) + .5) * 480 / 48)
wrap = lambda a: (a + 180) % 360 - 180


def load(which, procs):
    F = [f for f in sorted(glob.glob(str(S.LV.RAW / "*.npz")), key=lambda f: int(f[-14:-4])) if int(f[-14:-4]) >= EB.VAL0]
    F = [f for f in F if (int(f[-14:-4]) < EB.TEST0) == (which == "val")]
    with Pool(procs) as p:
        Q = [q for q in p.map(N.one, F, chunksize=1) if q is not None]
    D = {k: np.concatenate([q[k] for q in Q]) for k in Q[0]}
    for u, t in EB.LYING.items():
        keep = ~((D["run"] == u) & (D["step"] >= t))
        D = {k: x[keep] for k, x in D.items()}
    D["b"], D["r"], D["v"] = R.labels(D["pos"], D["head"])
    print(which, "runs", len(Q), "frames", len(D["b"]), flush=True)
    return D, D["know"] & ~(D["hold"][:, None] & (D["r"] < 0.13))


def pictures(name):
    """keys of the pictures a net or bearing head is made for: stored warped ones for v18c / b1, the even cut for the new ones"""
    old = name in (REF, REFHEAD)
    return ("fov_ep", "per_ep") if old else ("fov_u48", "per")


def encoder(name):
    E = hp.Encoder()
    E.load_state_dict(torch.load(hp.enc_path(*name.split("@")), map_location="cpu")["state_dict"])
    return E.eval()


def read(net, head, D, fov=None, per=None):
    """bearing of the goals [n,2] relative to the head"""
    H, enc = BH.load_head(head)
    assert enc == net, (enc, net)
    f, p = pictures(net)
    b = BH.predict(encoder(net), H, D[f] if fov is None else fov, D[p] if per is None else per, D["head"])[0]
    return wrap(b[:, 4:6] - D["head"][:, :1])


def sightings(D, nets, lo=.15, hi=1.1):
    P = D["pos"][:, 4:6]
    t, r = wrap(np.degrees(np.arctan2(P[..., 1], P[..., 0])) - D["head"][:, :1]), np.hypot(P[..., 0], P[..., 1])
    ok = (np.abs(D["head"][:, :1]) <= 7.5) & (r > lo) & (r < hi)
    for n in nets:
        ok &= S.net(n, D)["p"][:, 4:6] > 0
    return t, r, ok


def pooled(row):
    """near and middle together, % right per colour"""
    out = {}
    for c in N.COL:
        v = [row[z]["right%, steps, runs"][c] for z in N.ZONE]
        n = sum(q[1] for q in v)
        out[c] = round(sum(q[0] * q[1] for q in v if q[0] is not None) / n, 1)
    return out


def select(a):
    D, M = load("val", a.procs)
    out = {n: EB.score(n, D, M) for n in [REF] + a.nets}
    row = {n: {"near": w["near"]["mean of colours"], "middle": w["middle"]["mean of colours"], "mean": round((w["near"]["mean of colours"] + w["middle"]["mean of colours"]) / 2, 2),
               "bear": w["bear"]["both_all"]["bear"], "green": w["near"]["green as yellow"]} for n, w in out.items()}
    for n, r in row.items():
        print(n, r)
    best = {}
    for arm in sorted({n.split("@")[0] for n in a.nets}):
        T = {n: r for n, r in row.items() if n.startswith(arm + "@")}
        top = max(r["mean"] for r in T.values())
        best[arm] = min((n for n in T if T[n]["mean"] > top - 1), key=lambda n: T[n]["bear"])
    print("chosen", best)
    return {"rows": row, "chosen": best, "full": out}


def span(fn, t, b, run, n=2000):
    u, rng = np.unique(run), np.random.default_rng(0)
    q = [np.flatnonzero(run == x) for x in u]
    v = [fn(t[i], b[i]) for i in (np.concatenate([q[k] for k in rng.integers(0, len(u), len(u))]) for _ in range(n))]
    return [round(float(fn(t, b)), 3)] + [round(float(x), 3) for x in np.quantile(v, (.025, .975))]


def heads(a):
    D, _ = load("val", a.procs)
    t, r, ok = sightings(D, [REF, a.net])
    can, run, out = np.repeat(D["hold"][:, None], 2, 1), np.repeat(D["run"][:, None], 2, 1), {}
    for h, n in [(REFHEAD, REF)] + [(h, a.net) for h in a.heads]:
        b = read(n, h, D)
        e, c = np.abs(wrap(b - t)), ok & can & (np.abs(wrap(b - t)) < 30)
        out[h] = {"error with / without can": [round(float(e[ok & can].mean()), 2), round(float(e[ok & ~can].mean()), 2)], "sightings": [int((ok & can).sum()), int((ok & ~can).sum())],
                  "runs with can": int(len(np.unique(run[c]))), "factor": span(lambda t, b: (t * b).sum() / (b * b).sum(), t[c], b[c], run[c]),
                  "carry error": span(lambda t, b: (t * b).sum() / (t * t).sum(), t[c], b[c], run[c])}
        print(h, out[h], flush=True)
    best = min(a.heads, key=lambda h: sum(out[h]["error with / without can"]))
    print("chosen", best)
    return {"net": a.net, "rows": out, "chosen": best}


def rule5b(D, pairs):
    """mean |error| of each bearing head with the picture changed, on the same goals in view"""
    P = D["pos"][:, 4:6]
    t, r = np.degrees(np.arctan2(P[..., 1], P[..., 0])), np.hypot(P[..., 0], P[..., 1])
    ok = (np.abs(D["head"][:, :1]) < 5) & (r > .3) & (r < 1.1) & (np.abs(t) < 25) & D["v"][:, 4:6]
    for _, n in pairs:
        ok &= S.net(n, D)["p"][:, 4:6] > 0
    k = np.flatnonzero(ok.any(1))
    X = {q: D[q][k] for q in ("pos", "head", "fov_ep", "per_ep", "fov_u48", "per")}
    t, ok, out = wrap(t[k] - X["head"][:, :1]), ok[k], {"n": int(ok.sum())}
    (wu, pu) = G.cell_centres()
    lab = lambda uv: np.stack([G.label_cells(uv, p[4], p[5], h[0], h[1]) for p, h in zip(X["pos"], X["head"])])
    M, perm = {"fov_ep": lab(wu), "fov_u48": lab(EVEN), "per": lab(pu)}, np.random.default_rng(0).permutation(len(k))
    for h, n in pairs:
        f, p = pictures(n)
        out[h] = {}
        for m in ("none", "other", "grey", "noise", "board", "room_only"):
            b = read(n, h, X, HE.change(X[f], M[f], m, np.random.default_rng(0), perm), HE.change(X[p], M["per"], m, np.random.default_rng(0), perm))
            e = wrap(b - t)[ok]
            out[h][m] = {"mae": round(float(np.abs(e).mean()), 2), "slope": round(float(np.polyfit(t[ok], t[ok] + e, 1)[0]), 2), "r2": round(float(np.corrcoef(t[ok], t[ok] + e)[0, 1] ** 2), 3)}
        print(h, out[h], flush=True)
    return out


def final(a):
    D, M = load("test", a.procs)
    nets = [REF, a.net] + a.more
    W = {n: EB.score(n, D, M) for n in nets}
    out = {"nets": W, "rules": {}}
    r0 = W[REF]
    for n in nets[1:]:
        w, c, c0 = W[n], pooled(W[n]), pooled(r0)
        bear = {z: {q: round(100 * (w["bear"][z][q] / r0["bear"][z][q] - 1), 1) for q in ("bear", "dist%")} for z in ("both_all", "both_far", "both_close")}
        far = [round(x - y, 2) for x, y in zip(w["place"]["far off % of steps"], r0["place"]["far off % of steps"])]
        near, green = w["near"]["mean of colours"], [sum(w[z]["green as yellow"][q] for z in N.ZONE) for q in (0, 1)]   # plan: near + middle, of 277
        out["rules"][n] = {"2": {"near": near, "green": green, "ok": bool(near >= 90.9 and green[0] <= 12)},
                           "3": {"colours minus v18c": {k: round(c[k] - c0[k], 1) for k in c}, "bearing / distance % worse": bear, "far off points more": far,
                                 "ok": bool(all(c[k] >= c0[k] - 3 for k in c) and all(v <= 5 for z in bear.values() for v in z.values()) and all(v <= .5 for v in far))}}
    t, r, ok = sightings(D, [REF, a.net])
    can, run, E = np.repeat(D["hold"][:, None], 2, 1), np.repeat(D["run"][:, None], 2, 1), {}
    for h, n, f in ((REFHEAD, REF, REFFACTOR), (a.head, a.net, a.factor)):
        e = wrap(read(n, h, D) * np.where(can, f, 1.) - t)
        q = ok & can & (t < -8)
        q[:, 0] = False
        per = [float(np.median(e[q & (run == u)])) for u in np.unique(run[q])]
        E[h] = {"with / without can": [round(float(np.abs(e[ok & can]).mean()), 2), round(float(np.abs(e[ok & ~can]).mean()), 2)], "n": [int((ok & can).sum()), int((ok & ~can).sum())],
                "B right, median of runs": round(float(np.median(per)), 2), "B right runs / steps": [len(per), int(q.sum())]}
    x, y = E[a.head], E[REFHEAD]
    out["rules"][a.net]["4"] = {**E, "ok": bool(all(p <= q + .3 for p, q in zip(x["with / without can"], y["with / without can"])) and abs(x["B right, median of runs"]) <= 2.5)}
    bg = BG.background(D, [REF, a.net])
    z = lambda n, m: bg[n][m]["0.2-0.5"]
    A = {m: {"distance cm more": round(z(a.net, m)["shift_cm"] - z(REF, m)["shift_cm"], 1), "bearing deg more": round(z(a.net, m)["shift_deg"] - z(REF, m)["shift_deg"], 1)} for m in ("other", "grey", "noise")}
    oka = all(A[m]["distance cm more"] <= (.5 if m == "other" else 1) and A[m]["bearing deg more"] <= (1 if m == "other" else 1.5) for m in A) and z(a.net, "cover")["unseen%"] >= 80
    b5 = rule5b(D, [(REFHEAD, REF), (a.head, a.net)])
    x, y = b5[a.head], b5[REFHEAD]
    okb = all(x[m]["mae"] <= y[m]["mae"] + (1 if m == "noise" else .5) for m in ("other", "grey", "noise")) and x["room_only"]["r2"] <= .1 and abs(x["room_only"]["slope"]) <= .2
    out["rules"][a.net]["5"] = {"a": A, "covered unseen%": z(a.net, "cover")["unseen%"], "a ok": bool(oka), "b": b5, "b ok": bool(okb), "ok": bool(oka and okb)}
    out["background"] = bg
    for n, w in out["rules"].items():
        for k, v in w.items():
            print(n, "rule", k, json.dumps(v), flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=("select", "heads", "final"))
    ap.add_argument("--nets", nargs="+", default=[])
    ap.add_argument("--net"), ap.add_argument("--head"), ap.add_argument("--factor", type=float)
    ap.add_argument("--heads", nargs="+", default=[])
    ap.add_argument("--more", nargs="*", default=[], help="other nets, rules 2 and 3 only, for information")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    if a.stage == "final" and not a.final:
        ap.error("the test runs are scored once, at the end: --final")
    torch.set_num_threads(3)
    out = {"select": select, "heads": heads, "final": final}[a.stage](a)
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
