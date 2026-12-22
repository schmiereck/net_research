"""Yellow in the pusher after encoder fine-tuning (2026-12-22): every encoder with its OWN pusher head on the temporal
holdout (live episodes with stamp >= --from, never in any training), from scripts/hexa_cip_ft_data.py's npz.

Per test set (A = --from .. --b-from, the 11 episodes of the head study; B = >= --b-from, live A/B vh11; AB = both):
  - per colour (hexa_cip_holdout.table): recall in the pusher at p >= 0.1 / 0.5, false alarms (all, 0.15-0.40 m ahead,
    0.20-0.27 m "stop range", beside the pusher);
  - yellow: recall at matched stop-range false alarm (0.03 / 0.067 / 0.10 / 0.15) and AUC in-pusher vs stop range;
  - open-loop replay of the live capture rule (hv2, live since vh1) on the held-out yellow-task episodes.
--refit adds the head-study baseline: v17s frozen + linear head refitted on the training frames (yw 4, pixel hard
negatives), as in hexa_cip_holdout.

    python scripts/hexa_cip_ft_eval.py --tags v17s v17sfy v17sfy@1 v17sfk --refit --out results/hexa_cip_ft.jsonl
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
import hexa_overhead_export as ex  # noqa: E402
from hexa_cip_holdout import replay_hv, table  # noqa: E402
from hexa_cip_tune import fit, latents, replay_eps  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402


def yellow_roc(p, D, te):
    k = 3
    r = np.linalg.norm(D["pos"][:, k], axis=-1)
    pos = te & D["cip"][:, k] & D["cip_m"][:, k]
    neg = te & ~D["cip"][:, k] & D["cip_m"][:, k]
    stop = neg & (D["pos"][:, k, 0] > 0) & (r >= 0.20) & (r < 0.27)
    near = neg & (D["pos"][:, k, 0] > 0) & (r > 0.15) & (r < 0.40)
    out = {"n_pos": int(pos.sum()), "n_stop": int(stop.sum())}
    if not pos.any() or not stop.any():
        return out
    for fa in (0.03, 0.067, 0.10, 0.15):
        thr = float(np.quantile(p[stop, k], 1 - fa))
        out[f"stopfa{fa}"] = {"thr": round(thr, 3), "rec": round(float((p[pos, k] >= thr).mean()), 3),
                              "near_fa": round(float((p[near, k] >= thr).mean()), 3)}
    a, b = p[pos, k][:, None], p[stop, k][None, :]
    out["auc"] = round(float((a > b).mean() + 0.5 * (a == b).mean()), 3)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", nargs="+", required=True)
    ap.add_argument("--data", default="cip_live_v1.npz")
    ap.add_argument("--from", dest="frm", type=int, default=1797840622)
    ap.add_argument("--b-from", type=int, default=1797970000)
    ap.add_argument("--refit", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    torch.set_num_threads(12)
    d = np.load(hp.share_dir() / a.data)
    D = {x: d[x] for x in d.files}
    st = D["stamp"]
    sets = {"A": (st >= a.frm) & (st < a.b_from), "B": st >= a.b_from, "AB": st >= a.frm}
    print("frames", len(st), {k: int(v.sum()) for k, v in sets.items()}, flush=True)
    yeps = sorted({int(s) for s, t in zip(st, D["task"]) if s >= a.frm and t in (6, 7)})
    eps = replay_eps([str(s) for s in yeps], 3)
    for s, e in eps.items():
        e["code"] = np.load(next(ex.EP.glob(f"live_fsm_live_task*_{s}.npz")))["code_v0_raw"]
    runs = [(t, None) for t in a.tags] + ([("v17s", "refit")] if a.refit else [])
    for tag, mode in runs:
        nm, _, sd = tag.partition("@")          # tag@seed: checkpoint of another seed
        ck = torch.load(hp.enc_path(nm, int(sd or 0)), map_location="cpu")
        E = hp.Encoder()
        E.load_state_dict(ck["state_dict"])
        E.eval()
        C = torch.nn.Linear(hp.LAT, 4)
        C.load_state_dict(ck["cip_head"])
        Dh = dict(D)
        if E.cam_frame:
            Dh["head"] = hp.live_head(D["head"])
        H = latents(E, Dh)
        if mode == "refit":                    # head study: frozen encoder, linear head, colours 1 / 3 weight 4
            tr = st < a.frm
            Wn = D["cip_m"].astype(np.float32)
            for k in (1, 3):
                r = np.linalg.norm(D["pos"][:, k], axis=-1)
                hard = ((D["safety"] >> 2) & 1 == 1) & D["cip_m"][:, k] & ~D["cip"][:, k] & (r > 0.22)
                Wn[:, k] *= np.where(D["cip"][:, k] | hard, 4.0, 1.0)
            tt = torch.from_numpy(tr)
            C = fit(H[tt], torch.from_numpy(D["cip"].astype(np.float32))[tt], torch.from_numpy(Wn)[tt], C, 1e-3)
        with torch.no_grad():
            p = torch.sigmoid(C(H)).numpy()
        row = {"tag": tag + ("+head" if mode else ""), "data": a.data, "from": a.frm, "b_from": a.b_from}
        for nm, te in sets.items():
            row[nm] = {"table": table(p, D, te), "yellow_roc": yellow_roc(p, D, te)}
        rep = {}
        for s, e in eps.items():
            eh = dict(e)
            if E.cam_frame:
                eh["head"] = hp.live_head(e["head"])
            with torch.no_grad():
                pk = torch.sigmoid(C(latents(E, eh))).numpy()[:, 3]
            q = replay_hv(pk, e)
            rep[s] = [q["kind"], q["t"], q["first_gt"]]
        row["replay_Y_hv2"] = rep
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
