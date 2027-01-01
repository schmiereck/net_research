"""The standing pictures of cans at the goals (ProveNet near_goal.py, 2027-01-01; PLAN_ENCODER_61.md): loader with labels, and the
count for rule 1. Raw pictures stay on the private share; only 48x48 / 16x16 cuts are handed on.

Labels: robot and cans from the overhead camera before the pictures, head pan = ACTUAL angle (hexa_percept.live_head). Cans of the
set-up are trusted; any other can only if the overhead camera reads it steadily (valid >= 0.9), else no label at all.

Rule 1, fixed before the training (changed 2027-01-01 with antigravity, before any net saw 'pruefen'): a picture is right for a can if its
colour is reported (p > 0.5) and no colour that is not part of the set-up is reported nearer than 35 cm from the robot's centre.
Candidate against v18c@1:
  a  pictures right (48 cans x 9) at least 5 points more, and sign-flip test over the 36 set-ups one-sided p < 0.05 (a set-up is one block)
  b  cans right (at least 5 of 9 pictures) not fewer
  c  green as yellow (pictures with green but without yellow in the set-up, yellow reported nearer than 35 cm) at most 3 pictures more
'pruefen' is counted ONCE, at the very end: it needs --final.

    python scripts/hexa_near_goal.py --set lernen --nets v18c@1 evC@0 evC@1"""
import argparse, glob, json, math, sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from netresearch import hexa_percept as hp, hexa_res as R  # noqa: E402

COL = ["red", "green", "blue", "yellow"]
GOALS = np.array([[-.75, 0], [.75, 0]])


def load(which):
    """-> dict of arrays, 9 rows per set-up"""
    R.add_path(hp.ROOT.parent / "HexaPush")
    from hexa_overhead_export import side_edge
    F, O = sorted(glob.glob(str(hp.share_dir() / "near_goal" / which / "*.npz"))), []
    for n, f in enumerate(F):
        with np.load(f) as z:
            o, own = json.loads(str(z["overhead_before"])), [c["color"] for c in json.loads(str(z["cans"]))]
            rgb, cmd, goal, site = z["rgb"], np.stack([z["pan_target_deg"], z["tilt_target_deg"]], -1), str(z["goal"]), str(z["site"])
        pose = np.array(o["robot_xy_yaw"], np.float32)
        ok = np.array([c in own or o["cans"].get(c, {}).get("valid", 0) >= .9 for c in COL])
        ok &= [bool(o["cans"].get(c, {}).get("xy")) for c in COL]
        cans = np.array([o["cans"][c]["xy"] if k else (np.nan, np.nan) for c, k in zip(COL, ok)], np.float32)
        assert all(ok[COL.index(c)] for c in own), f
        pos = np.nan_to_num(hp.to_robot(np.concatenate([cans, GOALS]), pose)).astype(np.float32)
        act = hp.live_head(cmd.astype(np.float32))
        for i in range(len(rgb)):
            m = np.r_[ok, True, True]
            vis = [bool(m[k]) and hp.in_view(pos[k], float(act[i, 0]), float(act[i, 1]), 0., .11 if k < 4 else .15) for k in range(6)]
            r48, per = R.retina(rgb[i], "r48")
            O.append({"fov_r48": r48, "fov_u48": R.fovea(rgb[i], 48, True), "per": per, "cmd": cmd[i].astype(np.float32), "head": act[i],
                      "pos": pos, "vis": np.array(vis), "m": m, "edge": np.array([k >= 4 and bool(side_edge(pos[k], float(act[i, 0]))) for k in range(6)]),
                      "own": np.array([c in own for c in COL]), "setup": n, "frame": i, "name": f"{goal}{site}:{'+'.join(own)}", "goal": goal,
                      "robot": pose, "cans": cans, "rgb_at": colour_at(rgb[i], pos[:4], act[i])})
    return {k: np.array([q[k] for q in O]) for k in O[0]}


def colour_at(img, pos, act):
    """mean RGB of the patch where each can's middle should be (label check without any net)"""
    out = np.full((4, 3), np.nan, np.float32)
    f = (img.shape[0] / 2) / math.tan(math.radians(hp.FOVY / 2))
    for k, (x, y) in enumerate(pos):
        dx, dy = x - hp.CAM_X, y
        b = math.atan2(dy, dx) - math.radians(float(act[0]))
        r = math.hypot(dx, dy)
        if abs(b) > math.radians(hp.HFOV / 2 - 3) or r < .05:
            continue
        u = img.shape[1] / 2 - f * math.tan(b)
        v = img.shape[0] / 2 + f * math.tan(math.atan2(hp.CAM_Z - .07, r * math.cos(b)) + math.radians(float(act[1]) + hp.PITCH))
        u, v = int(u), int(min(v, img.shape[0] - 8))
        out[k] = img[max(v - 6, 0):v + 7, max(u - 6, 0):u + 7].reshape(-1, 3).mean(0)
    return out


def count(D, hit, pos):
    """hit [n,4] bool, pos [n,4,2] in the robot frame -> per can (set-up, colour) pictures right, and green as yellow"""
    foreign = hit & ~D["own"] & (np.hypot(pos[..., 0], pos[..., 1]) < .35)
    right, cans = hit & ~foreign.any(1)[:, None], {}
    for s in np.unique(D["setup"]):
        i = D["setup"] == s
        for k in np.flatnonzero(D["own"][i][0]):
            cans[f"{D['name'][i][0]}:{COL[k]}"] = int(right[i, k].sum())
    g = D["own"][:, 1] & ~D["own"][:, 3]
    return cans, [int(foreign[g, 3].sum()), int(g.sum())]


def flip(ref, new, flips=50000, seed=20270101):
    """ref, new: {set-up:colour: pictures right}; one-sided p that new is better, signs flipped per set-up"""
    U, i = np.unique([k.rsplit(":", 1)[0] for k in ref], return_inverse=True)
    t = np.bincount(i, [new[k] - ref[k] for k in ref], len(U))
    F = np.random.default_rng(seed).choice([-1, 1], (flips, len(U)))
    return float(((F @ t >= t.sum() - 1e-9).sum() + 1) / (flips + 1))


def main():
    import torch
    import hexa_even_score as S
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="lernen", choices=("lernen", "pruefen"))
    ap.add_argument("--nets", nargs="+", default=["v18c@1", "evC@0", "evC@1"], help="the first one is the reference")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    if a.set == "pruefen" and not a.final:
        ap.error("the test pictures are counted once, at the end: --final")
    torch.set_num_threads(3)
    D = load(a.set)
    D |= {"fov_ep": D["fov_r48"], "per_ep": D["per"], "pan_cmd": D["cmd"][:, 0], "tilt_cmd": D["cmd"][:, 1]}
    out = {}
    for n in a.nets:
        P = S.net(n, D)
        c, gy = count(D, P["p"][:, :4] > 0, P["pos"][:, :4])
        ok = {k: v >= 5 for k, v in c.items()}
        ref = out[a.nets[0]]["pictures right of 9"] if out else c
        b, w = sum(ok[k] and ref[k] < 5 for k in c), sum(not ok[k] and ref[k] >= 5 for k in c)
        out[n] = {"cans right": sum(ok.values()), "of": len(c), "per colour": {q: [sum(v for k, v in ok.items() if k.endswith(":" + q)), 12] for q in COL},
                  "single / pair": [sum(v for k, v in ok.items() if ("+" in k) == p) for p in (False, True)],
                  "green as yellow, pictures": gy, "better / worse than the first": [b, w], "pictures right %": round(100 * sum(c.values()) / (9 * len(c)), 1),
                  "pictures right % per colour": {q: round(100 * sum(v for k, v in c.items() if k.endswith(":" + q)) / 108, 1) for q in COL}, "pictures right of 9": c}
        R0 = out[a.nets[0]]
        gain, p = 100 * (sum(c.values()) - sum(ref.values())) / (9 * len(c)), flip(ref, c)
        out[n]["rule 1"] = {"gain points": round(gain, 1), "p": round(p, 4), "a": bool(gain >= 5 and p < .05), "b": out[n]["cans right"] >= R0["cans right"],
                            "c": gy[0] <= R0["green as yellow, pictures"][0] + 3}
        print(n, {k: v for k, v in out[n].items() if k != "pictures right of 9"}, flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
