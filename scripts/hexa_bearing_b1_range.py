"""Diagnosis (no forecast): goal bearing of b1 and of the position head where HexaPush's gyro pose uses it but the
acceptance (hexa_bearing_head_eval.py: 0.3-1.1 m, |bearing| < 25 deg, |pan| < 5) did not look: close by, far to the side.
Live test runs and validation runs; vis > 0.5 and > 0.8.

    python scripts/hexa_bearing_b1_range.py --out results/hexa_bearing_b1_range.jsonl
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
from hexa_bearing_head_eval import hb, hp, load_enc, read, wrap  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="")
a = ap.parse_args()
torch.set_num_threads(6)
z = np.load(hp.share_dir() / "bearing_v1.npz")
A = {k: z[k] for k in z.files}
q = np.flatnonzero(A["live"] & (A["split"] >= 1) & (np.abs(A["head"][:, 0]) < 7.5) & A["m"][:, 4:].any(1))
D = {k: v[q] for k, v in A.items()}
E, _ = load_enc("v18c", 1)
with torch.no_grad():
    vis = torch.sigmoid(E.vis(E.latent(*(torch.from_numpy(D[k]) for k in ("fov", "per", "head"))))).numpy()[:, 4:]
r = np.linalg.norm(D["pos"], axis=-1)[:, 4:]
tb = np.degrees(np.arctan2(D["pos"][..., 1], D["pos"][..., 0]))[:, 4:]
B = {"position": read(E, None, D["fov"], D["per"], D["head"])[0][:, 4:],
     "b1@0": read(E, hb.load_head("b1@0")[0], D["fov"], D["per"], D["head"])[0][:, 4:]}
hold, test = np.repeat(D["hold"][:, None], 2, 1), np.repeat(D["split"][:, None] == 2, 2, 1)
run = np.repeat(D["run"][:, None], 2, 1)
m = D["m"][:, 4:]
Z = {"r<0.3": r < 0.3, "0.3-1.1, <25deg": (r >= 0.3) & (r < 1.1) & (np.abs(tb) < 25),
     "0.3-1.1, >=25deg": (r >= 0.3) & (r < 1.1) & (np.abs(tb) >= 25), "r>1.1": r >= 1.1}
for th in (0.5, 0.8):
    for nm, c in Z.items():
        for s, sc in (("test", test), ("test+val", test | ~test)):
            for hn, hc in (("empty", ~hold), ("hold", hold)):
                w = m & (vis > th) & c & sc & hc
                o = {"vis": th, "zone": nm, "set": s, "pusher": hn, "n": int(w.sum()), "runs": len(np.unique(run[w]))}
                if w.sum():
                    for h, b in B.items():
                        e = wrap(b[w] - tb[w])
                        o[h] = {"mae": round(float(np.abs(e).mean()), 1), "p90": round(float(np.quantile(np.abs(e), 0.9)), 1),
                                "bias": round(float(e.mean()), 1), "gt25": int((np.abs(e) > 25).sum())}
                print(json.dumps(o), flush=True)
                if a.out:
                    with open(a.out, "a", encoding="utf-8") as fh:
                        fh.write(json.dumps(o) + "\n")
