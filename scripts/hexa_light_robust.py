"""Is the pusher head's colour reading independent of the lighting? (2026-12-23, lighting study.) The live frames of
the temporal holdout (cip_live_v1.npz, stamp >= --from) under fixed illuminant / white-balance changes, applied to
fovea and periphery alike (gains per channel, then saturation around grey, then gamma):

  neutral   no change
  warm      R x 1.20, G x 1.00, B x 0.75   (warm lamp, uncorrected)
  cool      R x 0.85, G x 1.00, B x 1.20
  green     R x 0.95, G x 1.12, B x 1.00   (the live camera's cast, once more)
  magenta   R x 1.05, G x 0.88, B x 1.05
  dim       x 0.6
  bright    x 1.4
  pale      saturation x 0.6
  vivid     saturation x 1.3

Per encoder (own pusher head) and condition: yellow recall in the pusher at p >= 0.1 / 0.5, stop-range false alarm
p >= 0.1, AUC in-pusher vs stop range, red / green / blue recall p >= 0.5; and the spread over the conditions
(max - min of yellow AUC, of yellow recall p >= 0.1, of the mean R/G/B recall).

    python scripts/hexa_light_robust.py --tags v17s v17sfy v17sfl v17sfl@1 --out results/hexa_light_robust.jsonl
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
from hexa_cip_twin import metrics  # noqa: E402
from hexa_cip_tune import latents  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

COND = {"neutral": ((1, 1, 1), 1.0, 1.0), "warm": ((1.20, 1.00, 0.75), 1.0, 1.0), "cool": ((0.85, 1.00, 1.20), 1.0, 1.0),
        "green": ((0.95, 1.12, 1.00), 1.0, 1.0), "magenta": ((1.05, 0.88, 1.05), 1.0, 1.0),
        "dim": ((0.6, 0.6, 0.6), 1.0, 1.0), "bright": ((1.4, 1.4, 1.4), 1.0, 1.0),
        "pale": ((1, 1, 1), 0.6, 1.0), "vivid": ((1, 1, 1), 1.3, 1.0)}


def light(img, gains, sat, gam):
    x = img.astype(np.float32) * np.array(gains, np.float32)[None, :, None, None]
    x = np.clip(x, 0, 255)
    grey = x.mean(1, keepdims=True)
    x = np.clip(grey + sat * (x - grey), 0, 255)
    return np.clip(255.0 * (x / 255.0) ** gam, 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", nargs="+", required=True)
    ap.add_argument("--data", default="cip_live_v1.npz")
    ap.add_argument("--from", dest="frm", type=int, default=1797840622)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    torch.set_num_threads(12)
    d = np.load(hp.share_dir() / a.data)
    te = d["stamp"] >= a.frm
    D = {x: d[x][te] for x in ("fov", "per", "head", "pos", "cip", "cip_m", "stamp")}
    sel = np.ones(len(D["stamp"]), bool)
    for tag in a.tags:
        nm, _, sd = tag.partition("@")
        ck = torch.load(hp.enc_path(nm, int(sd or 0)), map_location="cpu")
        E = hp.Encoder()
        E.load_state_dict(ck["state_dict"])
        E.eval()
        C = torch.nn.Linear(hp.LAT, 4)
        C.load_state_dict(ck["cip_head"])
        head = hp.live_head(D["head"]) if E.cam_frame else D["head"]
        row = {"tag": tag, "data": a.data, "from": a.frm, "n": int(len(head))}
        for c, (gn, sat, gam) in COND.items():
            fv, pr = light(D["fov"], gn, sat, gam), light(D["per"], gn, sat, gam)
            with torch.no_grad():
                z = C(latents(E, {"fov": fv, "per": pr, "head": head})).numpy()
            m = metrics(1 / (1 + np.exp(-z)), z, D, sel)
            row[c] = {"Y": {k: m["Y"][k] for k in ("rec0.1", "rec0.5", "stop_fa0.1", "auc")},
                      "R": m["R"]["rec0.5"], "G": m["G"]["rec0.5"], "B": m["B"]["rec0.5"]}
        cs = list(COND)
        row["spread"] = {"Y_auc": round(max(row[c]["Y"]["auc"] for c in cs) - min(row[c]["Y"]["auc"] for c in cs), 3),
                         "Y_rec0.1": round(max(row[c]["Y"]["rec0.1"] for c in cs) - min(row[c]["Y"]["rec0.1"] for c in cs), 3),
                         "RGB_rec0.5": round(max(np.mean([row[c][k] for k in "RGB"]) for c in cs)
                                             - min(np.mean([row[c][k] for k in "RGB"]) for c in cs), 3)}
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
