"""Why is "yellow in the pusher" easy in the sim and hard live? Diagnosis (2026-12-23, no forecast) on the light twins
(scripts/hexa_light_twin.py, variant L0 without camera look):
  1) 16 random yellow-in-pusher frames, live / twin (fovea, periphery) as an image + v17s yellow p (--png);
  2) mean colour of the fovea region rows 34-47, cols 14-33 (where a can in the pusher sits) per colour, live / twin;
  3) red can straight ahead: top / bottom image row of the red mask and coverage per distance band, live / twin.

    python scripts/hexa_cip_twin_diag.py --png <path>
"""
import argparse, colorsys, sys
from pathlib import Path
import numpy as np
import torch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from hexa_cip_tune import latents  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402
from PIL import Image  # noqa: E402
ap = argparse.ArgumentParser(); ap.add_argument("--png", default=None); a = ap.parse_args()
d = np.load(hp.share_dir() / "light_twin_v1.npz"); D = {x: d[x] for x in d.files}
print("== 1) yellow-in-pusher pairs")
y = np.flatnonzero(D["cip"][:, 3] & D["cip_m"][:, 3])
ck = torch.load(hp.enc_path("v17s", 0), map_location="cpu"); E = hp.Encoder(); E.load_state_dict(ck["state_dict"]); E.eval()
C = torch.nn.Linear(hp.LAT, 4); C.load_state_dict(ck["cip_head"])
with torch.no_grad():
    pl = torch.sigmoid(C(latents(E, {"fov": D["fov"][y], "per": D["per"][y], "head": D["head"][y]}))).numpy()[:, 3]
    pt = torch.sigmoid(C(latents(E, {"fov": D["fov_L0"][y], "per": D["per_L0"][y], "head": D["head"][y]}))).numpy()[:, 3]
rng = np.random.default_rng(0); pick = np.sort(rng.choice(len(y), 16, replace=False))
up = lambda a, s: np.kron(a.transpose(1, 2, 0), np.ones((s, s, 1), np.uint8))
tiles = []
for j in pick:
    i = y[j]
    col = np.concatenate([up(D["fov"][i], 2), up(D["fov_L0"][i], 2), up(D["per"][i], 6), up(D["per_L0"][i], 6)], 0)
    tiles.append(np.pad(col, ((0, 0), (0, 4), (0, 0)), constant_values=255))
    r = np.linalg.norm(D["pos"][i, 3]); print(j, int(D["stamp"][i]), "frame", int(D["frame"][i]) if "frame" in D else -1, "head", D["head"][i].round(0), "pos", D["pos"][i, 3].round(3), "p live %.2f twin %.2f" % (pl[j], pt[j]))
img = np.concatenate(tiles[:8], 1); img2 = np.concatenate(tiles[8:], 1)
if a.png:
    Image.fromarray(np.concatenate([img, np.full((8, img.shape[1], 3), 255, np.uint8), img2], 0)).save(a.png)
print("head tilt live in-pusher frames: share tilt<-5", (D["head"][y, 1] < -5).mean().round(2), "pan |.|>10", (np.abs(D["head"][y, 0]) > 10).mean().round(2))
print("pos x/y in pusher: x", np.percentile(D["pos"][y, 3, 0], [5, 50, 95]).round(3), "y", np.percentile(D["pos"][y, 3, 1], [5, 50, 95]).round(3))
print("p live/twin quantiles", np.percentile(pl, [25, 50, 75]).round(2), np.percentile(pt, [25, 50, 75]).round(2))
print("== 2) can-region colour")
rr = np.linalg.norm(D["pos"][:, :4], axis=-1)
far = (rr > 0.5).all(1) | ~D["cip_m"][:, :4].any(1)
for k, c in enumerate("RGBY"):
    sel = D["cip"][:, k] & D["cip_m"][:, k]
    out = []
    for src in ("fov", "fov_L0"):
        reg = D[src][:, :, 34:48, 14:34].astype(np.float32).mean((2, 3))
        a = reg[sel].mean(0); b = reg[far & (D["head"][:, 1] > -5)].mean(0)
        h, s, v = colorsys.rgb_to_hsv(*(a / 255))
        out.append(f"{src}: can-region RGB {a.round(0)} hue {h*360:.0f} sat {s:.2f} val {v:.2f} | empty RGB {b.round(0)}")
    print(c, sel.sum(), " || ".join(out))
print("== 3) red can extent by distance")
k = 0
r = np.linalg.norm(D["pos"][:, k], axis=-1); ahead = (D["pos"][:, k, 0] > 0) & (np.abs(D["pos"][:, k, 1]) < 0.06) & D["cip_m"][:, k]
fn = lambda f: f[:, 0] - np.maximum(f[:, 1], f[:, 2]) > 50
for lo, hi in ((0.09, 0.15), (0.15, 0.20), (0.20, 0.27), (0.27, 0.35), (0.35, 0.50)):
    sel = ahead & (r >= lo) & (r < hi)
    res = []
    for src in ("fov", "fov_L0"):
        m = fn(D[src][sel].astype(np.int32))
        top = np.where(m[:, :, 10:38].mean(2) > 0.3, np.arange(48)[None, :], 99).min(1)
        bot = np.where(m[:, :, 10:38].mean(2) > 0.3, np.arange(48)[None, :], -1).max(1)
        ok = top < 99
        res.append(f"{src}: top {np.median(top[ok]) if ok.any() else -1:.0f} bottom {np.median(bot[ok]) if ok.any() else -1:.0f} cover {np.median(m.mean((1,2))):.2f}")
    print(f"red {lo:.2f}-{hi:.2f} m n={sel.sum():3d}  " + " | ".join(res))
