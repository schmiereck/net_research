"""Diagnosis of bearing head b1 after its acceptance (no forecast): (1) unrounded room-only r2 / slope, (2) is the too
small sd repaired by ONE factor, fitted on the live validation runs and scored on the test runs, (3) rooms the head never
met: rooms of sim pictures, coloured blocks, pixel noise of rising strength mixed into the real room.
Sightings as in hexa_bearing_head_eval.py.

    python scripts/hexa_bearing_b1_diag.py --out results/hexa_bearing_b1_diag.jsonl
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
import hexa_bearing_head_eval as V  # noqa: E402
from hexa_bearing_head_eval import G, hb, hp, load_enc, wrap  # noqa: E402


def room(img, M, new):
    return np.where((M == G.BG)[:, None], new, img).astype(np.uint8)


def blocks(img, rng, c):
    n, _, h, w = img.shape
    b = rng.integers(0, 256, (n, 3, -(-h // c), -(-w // c)))
    return b.repeat(c, 2).repeat(c, 3)[:, :, :h, :w]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--heads", nargs="+", default=["b1@0", "b1@1"])
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(6)
    z = np.load(hp.share_dir() / "bearing_v1.npz")
    A = {k: z[k] for k in z.files}
    q = np.flatnonzero(A["live"] & (A["split"] >= 1) & (np.abs(A["head"][:, 0]) < 5) & A["m"][:, 4:].any(1))
    D = {k: v[q] for k, v in A.items()}
    E, _ = load_enc("v18c", 1)
    with torch.no_grad():
        vis = torch.sigmoid(E.vis(E.latent(*(torch.from_numpy(D[k]) for k in ("fov", "per", "head"))))).numpy()
    r = np.linalg.norm(D["pos"], axis=-1)
    tb = np.degrees(np.arctan2(D["pos"][..., 1], D["pos"][..., 0]))
    i, k = np.nonzero((D["m"] & (vis > 0.8) & (r > 0.3) & (r < 1.1) & (np.abs(tb) < 25))[:, 4:])
    k = k + 4
    t, hold, test = tb[i, k], D["hold"][i], D["split"][i] == 2
    rng = np.random.default_rng(0)
    perm = np.random.default_rng(0).permutation(len(q))
    F, P, MF, MP = D["fov"], D["per"], D["MF"], D["MP"]
    s = rng.choice(np.flatnonzero(~A["live"] & (A["split"] == 1)), len(q))      # sim validation pictures: whole picture as room
    pics = {"none": (F, P), "room_only": tuple(V.change(x, m, "room_only", rng, perm) for x, m in ((F, MF), (P, MP))),
            "sim_room": (room(F, MF, A["fov"][s]), room(P, MP, A["per"][s])),
            "blocks": (room(F, MF, blocks(F, rng, 12)), room(P, MP, blocks(P, rng, 4)))}
    for w in (0.25, 0.5, 1.0):
        pics[f"noise_{w}"] = tuple(room(x, m, (1 - w) * x + w * rng.integers(0, 256, x.shape)) for x, m in ((F, MF), (P, MP)))
    for h in a.heads:
        H, row = hb.load_head(h)[0], {"head": h}
        for m, (f, p) in pics.items():
            B, S = hb.predict(E, H, f, p, D["head"])
            b, sd = B[i, k], S[i, k]
            e = np.abs(wrap(b - t))
            for nm, c in (("empty", ~hold), ("hold", hold)):
                o = V.score(t[c], b[c], sd[c])
                if m == "room_only":
                    y = t[c] + wrap(b[c] - t[c])
                    o.update(r2_exact=round(float(np.corrcoef(t[c], y)[0, 1] ** 2), 4), slope_exact=round(float(np.polyfit(t[c], y, 1)[0]), 4))
                row[f"{m}_{nm}"] = o
            if m == "none":
                g = float(np.quantile((e / sd)[~test], 0.683))
                row["sd_factor_val"] = round(g, 2)
                row["test_in1sd"] = {nm: [round(float((e < x * sd)[c].mean()), 2) for x in (1, g)]
                                     for nm, c in (("empty", test & ~hold), ("hold", test & hold), ("all", test))}
                row["val_in1sd_raw"] = {nm: round(float((e < sd)[c].mean()), 2) for nm, c in (("empty", ~test & ~hold), ("hold", ~test & hold))}
        for x, y in row.items():
            print(x, y, flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
