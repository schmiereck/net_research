"""Does the picture net learn lying cans from simulation without getting worse at standing ones? evD (recipe of evC plus 10000
simulated episodes with lying cans) against evC, same seeds. Written and frozen BEFORE the training (LOGBUCH "Laufend",
2026-12-28). Local only, scores only.

Every net at its own thresholds per colour, fixed on vd16 as in hexa_even_bg (smallest value >= 0.5 with at most 0.5 % false steps).

  lying     red on its side in the pusher, live: 1798377444 from step 50, 1798413317 from step 35 (never trained on)
  standing  the 12 test runs without those steps: found with the head straight, false steps, bearing (hexa_res.score)
  sim       simulated episodes with own seeds (hexa_gen_even --set expert_lie_test), all colours; reported, decides nothing
Rule (fixed), means over the seeds:
  learned   lying red found >= 40 % AND at least twice evC AND more than evC in every seed
  no harm   no colour found more than 5 points less than evC, false steps per colour at most max(0.5 %, evC), bearing of
            all things in view and close ones (14-27 cm) at most 5 % worse
evD replaces evC as candidate only if both hold.

    python scripts/hexa_lie_score.py --nets evC@0 evC@1 evD@0 evD@1 --sim <dir of expert_lie_test> --out results/hexa_lie_score.json"""
import argparse, glob, json, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_even_score as S  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

pc = lambda x: round(100 * float(np.mean(x)), 1) if len(x) else None


def data(pool, runs):
    F = [f for f in sorted(glob.glob(str(S.LV.RAW / "*.npz"))) if int(f[-14:-4]) in runs]
    assert len(F) == len(runs)
    Q = pool.map(S.one, F, chunksize=1)
    return {k: np.concatenate([q[k] for q in Q]) for k in Q[0]}


def labels(D):
    D["b"], D["r"], D["v"] = S.R.labels(D["pos"], D["head"])
    return D


def threshold(p, V, k):
    neg = np.sort(p[~V["cip"][:, k] & V["cans_ok"][:, k], k])[::-1]
    return max(.5, float(np.nextafter(neg[int(.005 * len(neg))], 2)))


@torch.no_grad()
def sim_net(name, D):
    tag, s = name.split("@")
    ck = torch.load(hp.enc_path(tag, s), map_location="cpu")
    E, C, o = hp.Encoder(), torch.nn.Linear(hp.LAT, 4), []
    E.load_state_dict(ck["state_dict"]), C.load_state_dict(ck["cip_head"])
    E.eval()
    for j in range(0, len(D["fov"]), 1024):
        o.append(torch.sigmoid(C(E.feats(*(torch.from_numpy(D[k][j:j + 1024]) for k in ("fov", "per", "head")))[0])).numpy())
    return np.concatenate(o)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nets", nargs="+", default=["evC@0", "evC@1"])
    ap.add_argument("--sim", default="")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(4)
    with Pool(a.procs) as p:
        D, V = data(p, S.TEST), data(p, S.VD16)
    lying = lambda X: np.any([(X["run"] == r) & (X["step"] >= t) for r, t in S.LYING.items()], axis=0)
    L = {k: np.concatenate([X[k][lying(X)] for X in (D, V)]) for k in D}
    D = labels({k: x[~lying(D)] for k, x in D.items()})
    M = D["know"] & ~(D["hold"][:, None] & (D["r"] < 0.13))
    sim = None
    if a.sim:
        hp.FOV_KEY = "fovea_u48"
        sim = hp.load(a.sim)
        sim["lying"] = np.concatenate([np.load(f)["gt_can_lying"].astype(bool) for f in sorted(glob.glob(a.sim + "/*.npz"))])
    out = {"frames": {"standing": len(D["b"]), "lying": len(L["step"])}, "nets": {}}
    for n in a.nets:
        P, pv, pl = S.net(n, D), S.net(n, V)["cip"], S.net(n, L)["cip"]
        th, st, row = [threshold(pv, V, k) for k in range(4)], np.abs(D["pan_cmd"]) < 2, {"standing": {}}
        for k, c in enumerate(S.COL):
            i, j = D["cip"][:, k] & D["cans_ok"][:, k], ~D["cip"][:, k] & D["cans_ok"][:, k]
            row["standing"][c] = {"thr": round(th[k], 3), "found%": pc(P["cip"][i & st, k] >= th[k]), "n": int((i & st).sum()), "false%": round(100 * float((P["cip"][j, k] >= th[k]).mean()), 2)}
        i, j = L["cip"][:, 0] & L["cans_ok"][:, 0], ~L["cip"][:, 0] & L["cans_ok"][:, 0]
        row["lying"] = {"found%": pc(pl[i, 0] >= th[0]), "n": int(i.sum()), "false%": pc(pl[j, 0] >= th[0]), "n_out": int(j.sum()), "found_.5%": pc(pl[i, 0] >= .5), "false_.5%": pc(pl[j, 0] >= .5),
                        "per_run": {str(r): [pc(pl[i & (L["run"] == r), 0] >= th[0]), int((i & (L["run"] == r)).sum())] for r in S.LYING}}
        z = S.R.score(D, P, None, M)
        row["bearing"] = {k: z[k]["bear"] for k in ("both_all", "both_far", "both_close")}
        if sim is not None:
            ps, y, st = sim_net(n, sim), sim["cip"], (np.abs(sim["head"]) < 2).all(1)
            f = lambda m, k: [pc(ps[m[:, k] & st, k] >= th[k]), int((m[:, k] & st).sum())]
            row["sim"] = {c: {"lying": f(y & sim["lying"], k), "standing": f(y & ~sim["lying"], k), "lying_false": f(~y & sim["lying"], k)} for k, c in enumerate(S.COL)}
            m, q = y & sim["lying"] & st[:, None], ps >= np.array(th)
            row["sim"]["all"] = {"lying": [pc(q[m]), int(m.sum())], "standing": [pc(q[y & ~sim["lying"] & st[:, None]]), int((y & ~sim["lying"] & st[:, None]).sum())]}
        out["nets"][n] = row
    tags = sorted({n.split("@")[0] for n in a.nets})
    seeds = lambda t: sorted(n for n in a.nets if n.startswith(t + "@"))
    m = lambda t, *k: float(np.mean([__import__("functools").reduce(lambda d, x: d[x], k, out["nets"][n]) for n in seeds(t)]))
    for t in [t for t in tags if t != "evC" and "evC" in tags]:
        won = [out["nets"][x]["lying"]["found%"] > out["nets"][y]["lying"]["found%"] for x, y in zip(seeds(t), seeds("evC"))]
        learned = m(t, "lying", "found%") >= 40 and m(t, "lying", "found%") >= 2 * m("evC", "lying", "found%") and all(won)
        pts = {c: round(m(t, "standing", c, "found%") - m("evC", "standing", c, "found%"), 1) for c in S.COL}
        fa = {c: [round(m(x, "standing", c, "false%"), 2) for x in (t, "evC")] for c in S.COL}
        be = {k: round(100 * (m(t, "bearing", k) / m("evC", "bearing", k) - 1), 1) for k in ("both_all", "both_close")}
        harm = not (min(pts.values()) >= -5 and all(x <= max(.5, y) for x, y in fa.values()) and max(be.values()) <= 5)
        out["rule " + t] = {"lying_found%": [round(m(t, "lying", "found%"), 1), round(m("evC", "lying", "found%"), 1)], "learned": bool(learned), "found_points": pts, "false%": fa,
                            "bearing_change%": be, "no_harm": not harm, "replaces_evC": bool(learned and not harm)}
    print(json.dumps(out, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
