"""Acceptance 2b, extra tables next to the frozen verdict of hexa_standstill.py --accept: the same windows split into
provoked runs (deliberately stalled, user 2026-12-27) and natural ones, by run and by rail. Changes no threshold and no rule.

    python scripts/hexa_standstill_split.py --out results/hexa_standstill_split.json
"""
import argparse, glob, json
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import hexa_standstill as H

PROVOKED = (1798405713, 1798406019, 1798406711, 1798407229, 1798407541, 1798407800)
NO_STALL = 1798405713                                          # delivered its can, HighLevel: counts nowhere


def row(D, S, W):
    out = {"stands": int(S.sum()), "stand_runs": len(np.unique(D["run"][S])), "walks": int(W.sum())}
    for k, th in H.TH.items():
        x = D[k]
        out[k] = {"auc": round(H.auc(x[S], x[W]), 3), "found": int((x[S] < th).sum()), "false": int((x[W] < th).sum()),
                  "stand_q10_50_90": [round(float(q), 1) for q in np.quantile(x[S], (.1, .5, .9))] if S.any() else None,
                  "walk_q05_10_50": [round(float(q), 1) for q in np.quantile(x[W], (.05, .1, .5))] if W.any() else None}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    F = [f for f in sorted(glob.glob(str(H.HX / "episodes" / "live_fsm" / "live_fsm_*.npz")))
         if Path(f).stem[-10:].isdigit() and int(Path(f).stem[-10:]) > 1798269768]
    with Pool(a.procs) as p:
        R = [r for q in p.imap(H.one, F, chunksize=1) for r in q]
    D = {k: np.array([r[k] for r in R]) for k in R[0]}
    near, prov = D["gap"] < 0.26, np.isin(D["run"], PROVOKED)
    S, W = near & (D["way"] < 0.5), near & (D["way"] > 1.8)
    out = {"runs": len(F), "all": row(D, S, W), "without_1798405713": row(D, S, W & (D["run"] != NO_STALL)),
           "provoked_stands_all_walks": row(D, S & prov, W), "natural_stands_all_walks": row(D, S & ~prov, W),
           "provoked_runs_only": row(D, S & prov, W & prov), "natural_runs_only": row(D, S & ~prov, W & ~prov),
           "by_run": {int(r): row(D, S & (D["run"] == r), W) for r in np.unique(D["run"][S])},
           "stands": [{k: (int(r[k]) if k in ("run", "t") else round(float(r[k]), 2)) for k in ("run", "t", "way", "gap", "turn", "best", "rows")}
                      for r, s in zip(R, S) if s],
           "false_by_run": {int(r): [int((W & (D["run"] == r)).sum()), int((W & (D["run"] == r) & (D["best"] < H.TH["best"])).sum())]
                            for r in np.unique(D["run"][W])}}
    for k, v in out.items():
        print(k, json.dumps(v))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
