"""Background test of a goal-distance read-out (2026-12-23, user: the net may learn the distance to the goal board,
but must never memorise the background). Live temporal holdout (cip_live_v1, stamp >= 1797840622), frames with a goal
within 22 deg of the camera axis. Every fovea / periphery cell is labelled board / table (incl. rails) / background by
casting its centre ray (retina_v1 cell boxes, pinhole fovy 41 at 640x480, lens 0.045 m ahead and 0.13 m high, pitch
-6.5 deg + tilt, actual pan) into the arena, whose pose follows from the two goals' robot-frame positions (overhead
truth). Then the background cells are replaced (noise / grey / other frame's background) or the board cells covered
with the frame's table colour, and the range head's goal distance and the encoder's goal visibility are compared.

    python scripts/hexa_goal_bg_test.py --tags v18c@1 --out results/hexa_goal_bg_test.jsonl
    python scripts/hexa_goal_bg_test.py --tags v18c@1 --png 6      # mask overlays into the scratch folder only
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from netresearch import hexa_percept as hp  # noqa: E402
from netresearch import hexa_rl  # noqa: E402
from hexa_range_eval import load_enc  # noqa: E402

hexa_rl.hexapush()
from sim.retina import _get_grid_spec  # noqa: E402

TX, TY = 0.75, 0.40                 # half inner table size (HexaPush sim)
GW, GH = 0.21, 0.15                 # goal board
CX, CZ, PITCH, FOVY = 0.045, 0.13, -6.5, 41.0
BINS = ((0.15, 0.2), (0.2, 0.35), (0.35, 0.5), (0.5, 0.7))
BG, TABLE, BOARD = 0, 1, 2


def cell_centres():
    s = _get_grid_spec(480, 640)
    fu, fv = (s.fov_x0 + s.fov_x1) / 2, (s.fov_y0 + s.fov_y1) / 2
    pu, pv = (s.per_x0 + s.per_x1) / 2, (s.per_y0 + s.per_y1) / 2
    return np.meshgrid(fu, fv), np.meshgrid(pu, pv)


def label_cells(uv, g4, g5, pan, tilt):
    """uv = (U, V) pixel centres [h,w]; goals A / B in the robot frame; pan / tilt deg -> labels [h,w]."""
    U, V = uv
    f = 240.0 / math.tan(math.radians(FOVY / 2))
    d = np.stack([np.ones_like(U), -(U - 320.0) / f, -(V - 240.0) / f], -1)
    c, a = math.radians(tilt + PITCH), math.radians(pan)
    x = d[..., 0] * math.cos(c) - d[..., 2] * math.sin(c)
    z = d[..., 0] * math.sin(c) + d[..., 2] * math.cos(c)
    y = d[..., 1]
    dx, dy = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
    ex = (g5 - g4) / np.linalg.norm(g5 - g4)
    ey = np.array([-ex[1], ex[0]])
    mid = (g4 + g5) / 2
    o = np.array([CX, 0.0]) - mid
    ox, oy = float(o @ ex), float(o @ ey)                    # lens in the arena frame
    wx, wy = dx * ex[0] + dy * ex[1], dx * ey[0] + dy * ey[1]   # ray direction in the arena frame
    lab = np.full(U.shape, BG, np.int8)
    big = 1e9
    t_board = np.full(U.shape, big)
    for sx in (-1, 1):                                        # board planes x = +-TX
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (sx * TX - ox) / wx
        yy, zz = oy + t * wy, CZ + t * z
        hit = (t > 0) & (np.abs(yy) <= GW / 2 + 0.01) & (zz >= 0) & (zz <= GH + 0.01)
        t_board = np.where(hit & (t < t_board), t, t_board)
    with np.errstate(divide="ignore", invalid="ignore"):
        tt = np.where(z < 0, -CZ / z, big)
    xx, yy = ox + tt * wx, oy + tt * wy
    t_table = np.where((np.abs(xx) <= TX + 0.02) & (np.abs(yy) <= TY + 0.02), tt, big)
    t_rail = np.full(U.shape, big)                            # rails / rim up to 6 cm around the table: scene, too
    for axis, lim in ((0, TX + 0.02), (1, TY + 0.02)):
        for sgn in (-1, 1):
            w, oo = (wx, ox) if axis == 0 else (wy, oy)
            with np.errstate(divide="ignore", invalid="ignore"):
                t = (sgn * lim - oo) / w
            zz = CZ + t * z
            other = (oy + t * wy) if axis == 0 else (ox + t * wx)
            olim = (TY + 0.02) if axis == 0 else (TX + 0.02)
            hit = (t > 0) & (zz >= 0) & (zz <= 0.06) & (np.abs(other) <= olim + 0.06)
            t_rail = np.where(hit & (t < t_rail), t, t_rail)
    lab[(t_table < big) | (t_rail < big)] = TABLE
    lab[(t_board < big) & (t_board <= np.minimum(t_table, t_rail))] = BOARD
    return lab


def masks(pos, head):
    (fu, fv), (pu, pv) = cell_centres()
    pan = hp.live_head(head)[:, 0]
    MF = np.stack([label_cells((fu, fv), pos[i, 4], pos[i, 5], pan[i], head[i, 1]) for i in range(len(pos))])
    MP = np.stack([label_cells((pu, pv), pos[i, 4], pos[i, 5], pan[i], head[i, 1]) for i in range(len(pos))])
    return MF, MP


def perturb(img, M, mode, rng, other=None, Mo=None):
    """img [n,3,h,w] u8, M [n,h,w] labels -> perturbed copy."""
    x = img.copy()
    n = len(x)
    if mode in ("noise", "grey", "other"):
        sel = (M == BG)[:, None].repeat(3, 1)
        if mode == "noise":
            x[sel] = rng.integers(0, 256, size=int(sel.sum()), dtype=np.uint8)
        elif mode == "grey":
            x[sel] = 128
        else:                                                 # background cells of another frame (grey where it has none)
            src = other.copy()
            src[~(Mo == BG)[:, None].repeat(3, 1)] = 128
            x[sel] = src[sel]
    elif mode == "cover":                                     # board cells -> the frame's median table colour
        for i in range(n):
            t = M[i] == TABLE
            col = np.median(x[i][:, t], axis=1) if t.any() else np.array([128, 128, 128])
            b = M[i] == BOARD
            x[i][:, b] = col.astype(np.uint8)[:, None]
    return x


def read(E, Rg, fov, per, head, gk):
    with torch.no_grad():
        P, V, R = hp.rng_predict(E, Rg, fov, per, head)
    i = np.arange(len(gk))
    return R["dist_cls"][i, gk], V[i, gk]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", nargs="+", default=["v18c@1"])
    ap.add_argument("--out", default="")
    ap.add_argument("--png", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    torch.set_num_threads(4)
    d = np.load(hp.share_dir() / "cip_live_v1.npz")
    sel = np.flatnonzero(d["stamp"] >= 1797840622)
    pos, head = d["pos"][sel], d["head"][sel]
    pan = head[:, 0]
    rows = []
    for g in (4, 5):                                          # one row per (frame, goal in view)
        rc, b = hp.cam_rel(pos[:, g], pan)
        r = np.linalg.norm(pos[:, g], axis=-1)
        ok = (np.abs(b) < 22) & (pos[:, g, 0] > 0) & (r >= BINS[0][0]) & (r < BINS[-1][1])
        rows += [(int(j), g, float(r[j])) for j in np.flatnonzero(ok)]
    idx = np.array([j for j, _, _ in rows])
    gk = np.array([g for _, g, _ in rows])
    rt = np.array([x for _, _, x in rows], np.float32)
    fov, per, hd, ps = d["fov"][sel][idx], d["per"][sel][idx], head[idx], pos[idx]
    MF, MP = masks(ps, hd)
    print("rows", len(idx), "fovea bg / table / board share", [round(float((MF == k).mean()), 3) for k in (BG, TABLE, BOARD)],
          "periphery", [round(float((MP == k).mean()), 3) for k in (BG, TABLE, BOARD)], flush=True)
    if a.png:
        from PIL import Image
        out = Path(r"C:/Users/thomas/AppData/Local/Temp/claude/s/610701227671/scratchpad")
        pick = np.linspace(0, len(idx) - 1, a.png).astype(int)
        tint = np.array([[255, 0, 255], [0, 0, 0], [0, 255, 255]], np.float32)
        for q in pick:
            im = fov[q].transpose(1, 2, 0).astype(np.float32)
            ov = np.where((MF[q] == TABLE)[..., None], im, 0.5 * im + 0.5 * tint[MF[q]])
            Image.fromarray(np.concatenate([im, ov], 1).clip(0, 255).astype(np.uint8)).resize((384, 192), Image.NEAREST).save(
                out / f"goalmask_{q}_r{rt[q]:.2f}.png")
        return
    rng = np.random.default_rng(a.seed)
    perm = rng.permutation(len(idx))
    for tag in a.tags:
        t, s = (tag.split("@") + ["0"])[:2]
        E, Rg = load_enc(t, int(s))
        base_d, base_v = read(E, Rg, fov, per, hd, gk)
        res = {"tag": tag, "n": int(len(idx)), "from": 1797840622,
               "bg_share_fovea": round(float((MF == BG).mean()), 3), "bg_share_periph": round(float((MP == BG).mean()), 3)}
        for mode in ("base", "noise", "grey", "other", "cover"):
            if mode == "base":
                dd, vv = base_d, base_v
            else:
                f2 = perturb(fov, MF, mode, rng, fov[perm], MF[perm])
                p2 = perturb(per, MP, mode, rng, per[perm], MP[perm])
                dd, vv = read(E, Rg, f2, p2, hd, gk)
            o = {}
            for lo, hi in BINS + ((0.2, 0.5),):
                m = (rt >= lo) & (rt < hi)
                o[f"{lo}-{hi}"] = {"n": int(m.sum()),
                                   "err_med_cm": round(float(np.median(np.abs(dd[m] - rt[m]))) * 100, 1),
                                   "err_p90_cm": round(float(np.percentile(np.abs(dd[m] - rt[m]), 90)) * 100, 1),
                                   "shift_med_cm": round(float(np.median(np.abs(dd[m] - base_d[m]))) * 100, 1),
                                   "vis_med": round(float(np.median(vv[m])), 3),
                                   "vis_lt0.5": round(float(np.mean(vv[m] < 0.5)), 3)}
            res[mode] = o
            print(tag, mode, json.dumps(o), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(res) + "\n")


if __name__ == "__main__":
    main()
