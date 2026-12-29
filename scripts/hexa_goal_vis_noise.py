"""Goal sightings of the error model (hexa_obsv2_noise.py), split by the confidence of the net: 0.5 to 0.9 and from 0.9 on. Question of
HighLevel 2026-12-29: GyroPose moves the pose only from 0.9 on (HexaPush 9053827). Same live runs, nets and formulas; nothing trained, no
noise file changed.     python scripts/hexa_goal_vis_noise.py --out results/hexa_goal_vis_noise.json
  --write NAME  new noise file = --base plus "levels" in every distance class of the goals and in "false" A / B, old keys untouched:
     states 0 not seen, 1 unsure (p 0.5 to 0.9), 2 sure (p over 0.9)
     start   shares of the states on the first step (here: the shares over all steps, as p_seen is used today)
     matrix  transition per step, row = state before; rows seen rarely lean on the shares (2 pseudo steps)
     false: "levels" in A / B only where the true board is 45 deg or more from straight ahead ("elsewhere"); new key "edge" (A and B together):
            not in view by the geometry, but less than 45 deg away. There most sightings are the true board at the edge of the picture:
            near_true = share of the unsure / sure ones reported at the true place, with their error (bearing sd deg, range ratio and sd)
     n, steps_from   steps per state; how often a row was left"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hexa_obsv2_noise as Q  # noqa: E402
from netresearch import hexa_bearing as B, hexa_percept as hp, hexa_res as R  # noqa: E402


def rows():
    """per straight step and goal: run*10+goal, step, goal, p, true bearing, true range, reported bearing, reported range, in view, can held"""
    keep, sig = [], torch.sigmoid                                # load() keeps only p > 0.5; the p are caught on the way
    torch.sigmoid = lambda x: (keep.append(sig(x).numpy()), sig(x))[1]
    try:
        L = Q.load(argparse.Namespace(enc="v18c@1", bear="b1@0", last_learned=1798101895, cip_after=1798025531, until=1798413317))
    finally:
        torch.sigmoid = sig
    P, S = np.concatenate([p for p in keep if p.ndim == 2 and p.shape[1] == 6]), []
    L = [D for D in L if "vis" in D]
    assert len(P) == sum(len(D["ok"]) for D in L)
    for D in L:
        T = len(D["ok"]); p, P = P[:T], P[T:]
        assert ((p > .5) == D["vis"]).all()
        v = R.labels(D["true"], np.stack([D["pan"], np.zeros(T)], -1))[2]
        for t in np.flatnonzero(D["ok"] & (np.abs(D["pan"]) < 7.5)):
            for i in (4, 5):
                x, y = D["true"][t, i]
                S.append((D["run"] * 10 + i, t, i, p[t, i], np.degrees(np.arctan2(y, x)), np.hypot(x, y), D["bear"][t, i], D["dist"][t, i], v[t, i], D["cip"][t].any()))
    S = np.array(S, float)
    return S[np.lexsort((S[:, 1], S[:, 0]))], len(L)


def level(p):
    return (p > .5).astype(int) + (p > .9)


def levels(q):
    st, j = level(q[:, 3]), (np.diff(q[:, 1]) == 1) & (np.diff(q[:, 0]) == 0)
    n = np.bincount(st, minlength=3); m = n / len(st); M = np.zeros((3, 3))
    np.add.at(M, (st[:-1][j], st[1:][j]), 1); left = M.sum(1)
    M = (M + 2 * m) / (left[:, None] + 2)
    rng, x, sim = np.random.default_rng(0), 0, []               # does the chain keep the shares?
    first = np.r_[True, ~j]; cs, cm = np.cumsum(m), np.cumsum(M, 1)
    for _ in range(max(1, 100000 // len(st))):
        for f in first:
            x = min(2, int(np.searchsorted(cs if f else cm[x], rng.random()))); sim.append(x)
    return {"start": [round(float(v), 5) for v in m], "matrix": [[round(float(v), 5) for v in w] for w in M], "n": n.tolist(), "steps_from": left.astype(int).tolist(),
            "check_shares_chain": [round(float(v), 4) for v in np.bincount(sim, minlength=3) / len(sim)]}


def write(S, base, name):
    root = Path(__file__).resolve().parents[1] / "results"; d = json.loads((root / f"{base}.json").read_text(encoding="utf-8"))
    for h, c in ((0, "no_can"), (1, "with_can")):
        for k, r0, r1 in Q.GOAL:
            d["goals"][c][k]["levels"] = levels(S[(S[:, 8] > 0) & (S[:, 9] == h) & (S[:, 5] >= r0) & (S[:, 5] < r1)])
        for i, g in ((4, "A"), (5, "B")):
            q = S[(S[:, 8] == 0) & (S[:, 9] == h) & (S[:, 2] == i) & (np.abs(S[:, 4]) >= EDGE)]
            d["goals"][c]["false"][g]["levels"] = levels(q); q = q[level(q[:, 3]) > 0]
            d["goals"][c]["false"][g]["levels"]["near_true"] = round(float(near_true(q).mean()), 2)
            print(c, "false elsewhere", g, d["goals"][c]["false"][g]["levels"])
        q = S[(S[:, 8] == 0) & (S[:, 9] == h) & (np.abs(S[:, 4]) < EDGE)]; e = d["goals"][c]["false"]["edge"] = {"max_bearing_deg": EDGE, "levels": levels(q)}
        e["near_true"] = [round(float(near_true(q[level(q[:, 3]) == v]).mean()), 2) for v in (1, 2)]
        w = q[(level(q[:, 3]) > 0) & near_true(q)]; b, r = Q.wrap(w[:, 6] - w[:, 4]), np.log(w[:, 7] / w[:, 5])
        e["error"] = {"n": len(w), "toward_middle_deg": round(float(np.mean(-b * np.sign(w[:, 4]))), 1), "bearing_sd_deg": round(float(np.std(-b * np.sign(w[:, 4]))), 1), "range_ratio": round(float(np.exp(np.median(r))), 2), "range_sd": round(float(np.std(r)), 2)}
        w = q[(level(q[:, 3]) > 0) & ~near_true(q)]; e["other_n"] = len(w)
        print(c, "false edge", e)
        print(c, "<30", d["goals"][c]["<30"]["levels"])
    d["made_with"]["goal_levels"] = f"scripts/hexa_goal_vis_noise.py on {base}: 0 not seen, 1 p 0.5 to 0.9, 2 p over 0.9"
    assert not (root / f"{name}.json").exists() or name != base
    (root / f"{name}.json").write_text(json.dumps(d, indent=1), encoding="utf-8")


EDGE = 45.0


def near_true(q):
    r = q[:, 7] / q[:, 5]
    return (np.abs(Q.wrap(q[:, 6] - q[:, 4])) < 25) & (r > .6) & (r < 1.6)


def where_false(S):
    """Is a false goal really somewhere else, or the true board at the edge of the picture?"""
    q = S[S[:, 8] == 0]
    for n, k in (("unsure", level(q[:, 3]) == 1), ("sure", level(q[:, 3]) == 2)):
        near = near_true(q); edge = np.abs(q[:, 4]) < EDGE
        print("false", n, int(k.sum()), "| reported within 25 deg and 0.6 to 1.6 of the true place", int((k & near).sum()), "| true board within 45 deg of straight ahead", int((k & edge).sum()),
              "| runs", len(np.unique(q[k, 0] // 10)), "| bearing q10/50/90", np.quantile(q[k, 6], (.1, .5, .9)).round(0), "range", np.quantile(q[k, 7], (.1, .5, .9)).round(2))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="results/hexa_goal_vis_noise.json"); ap.add_argument("--write", default=""); ap.add_argument("--base", default="obsv2_noise_v1b"); a = ap.parse_args()
    torch.set_num_threads(4)
    S, n = rows(); where_false(S)
    if a.write:
        return write(S, a.base, a.write)
    out = {"runs": n}
    for name, lo, hi in (("from 0.5 (noise file)", .5, 2), ("0.5 to 0.9", .5, .9), ("from 0.9", .9, 2)):
        W = S.copy(); W[:, 3] = (S[:, 3] > lo) & (S[:, 3] < hi) if lo == .5 else S[:, 3] >= lo
        o = out[name] = {}
        for h, c in ((0, "no_can"), (1, "with_can")):
            for k, r0, r1 in Q.GOAL:
                q = W[(W[:, 8] > 0) & (W[:, 9] == h) & (W[:, 5] >= r0) & (W[:, 5] < r1)]
                o[f"{c} {k}"] = {"seen": int(q[:, 3].sum()), **Q.sight(q)}
            for i, g in ((4, "A"), (5, "B")):
                q = W[(W[:, 8] == 0) & (W[:, 9] == h) & (W[:, 2] == i)]
                o[f"{c} false {g}"] = {"seen": int(q[:, 3].sum()), **Q.false(q)}
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    for name in out:
        if name != "runs":
            print("\n" + name)
            for k, v in out[name].items():
                b, r = v.get("bearing_deg", {}), v.get("range", {})
                print(f"  {k:18} n {v['n']:5} seen {v['seen']:5} p {v.get('p_seen', v.get('p'))} | " + (f"after seen/missed {v.get('p_seen_after_seen')}/{v.get('p_seen_after_missed')} | bearing scale {b['scale']} sd {b['sd']} gross {b['p_gross']} run {b['run_bias_sd']} | range ratio {r['ratio']} sd {r['sd']} p90 {r['p90']} run {r['run_sd']}" if b else ""))


if __name__ == "__main__":
    main()
