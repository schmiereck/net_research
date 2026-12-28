"""Would looking down help with a lying can in the pusher? Question of HighLevel 2026-12-28; diagnosis without forecast,
simulator only, nets as they are (none has learned lying cans in the simulator). Static scenes of the encoder recipe (sim_s1_v6, real
look): one can put into the pusher, standing or lying, places drawn from the live steps with red lying (standing: 12-13 cm ahead);
axis of the lying can at random, the same scene once without that can (false alarms). Each scene at head tilt 0 and -9.93.

Read-outs: pusher head of v17s and v18c@1 (p >= 0.5), position head of v18c@1 (visible and inside the pusher pocket).
seen = share of the 2304 fovea cells that change by more than 20 grey levels when the can is taken away.

--u48: the same scenes, evenly cut fovea, for nets like evC (at 0.5 and at their live thresholds from hexa_lie_score).

    python scripts/hexa_tilt_lying.py --out results/hexa_tilt_lying.json
    python scripts/hexa_tilt_lying.py --u48 evC@0 evC@1 evD@0 evD@1 --out results/hexa_tilt_lying_u48.json"""
import argparse, glob, json, math, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT.parent / "HexaPush")]
from netresearch import hexa_percept as hp  # noqa: E402

LIVE = ((1798413317, 35), (1798377444, 50), (1798197799, 40))
TILT = (0.0, -9.925926)
COL = ["red", "green", "blue", "yellow"]


def places():
    out = []
    for s, a in LIVE:
        with np.load(glob.glob(str(ROOT.parent / "HexaPush" / "data" / "episodes" / "live_fsm" / f"*{s}.npz"))[0], allow_pickle=True) as z:
            ok = z["gt_valid"] & (np.abs(z["gt_dt_ms"]) <= 60) & z["gt_can_in_pusher"][:, 0] & (np.arange(len(z["gt_valid"])) >= a)
            out += [hp.to_robot(z["gt_cans_xy"][t, :1], z["gt_robot_xy_yaw"][t].astype(float))[0] for t in np.flatnonzero(ok)]
    return np.array(out)


def part(job):
    seed, n, P = job
    from dataclasses import replace
    import sim.hexapush_sim as H
    from sim.retina import extract_retina_v1
    from netresearch.hexa_res import fovea
    R = H.Randomization(can_bands_p=0.0, can_light_lid_p=0.0, can_rim_p=0.9, can_real_rgb_p=0.7, can_rubber_p=1.0,   # as sim.generate
                        clutter_p=0.8, goal_look_p=0.8, real_look_p=0.9, camera_look=True)
    sim = H.HexaPushSim(H.SimConfig(spec="sim_s1_v6", rand=R), seed=seed)
    camera, clean = sim.cfg, replace(sim.cfg, rand=replace(sim.cfg.rand, camera_look=False, pixel_noise=0.0))
    g, out = np.random.default_rng(seed), []
    for _ in range(n):
        sim.reset(0)
        k = int(g.integers(4))
        x, y, yaw = g.uniform(-0.35, 0.35), g.uniform(-0.1, 0.1), g.uniform(-math.pi, math.pi)
        q = sim.data.qpos
        for a in sim.can_adr:                                  # nobody else close to the pusher
            if math.hypot(q[a] - x, q[a + 1] - y) < 0.35:
                q[a:a + 2] = (-0.6 if x > 0 else 0.6) + g.uniform(-.05, .05), g.uniform(-.3, .3)
        q[[sim.j["rx"], sim.j["ry"], sim.j["ryaw"]]] = x, y, yaw
        for kind in ("standing", "lying", "none"):
            a = sim.can_adr[k]
            f, l = P[g.integers(len(P))] if kind == "lying" else (g.uniform(.12, .13), g.normal(0, .01))
            c, s = math.cos(yaw), math.sin(yaw)
            q[a:a + 3] = x + c * f - s * l, y + s * f + c * l, H.CAN_R + .001 if kind == "lying" else H.CAN_H / 2
            q[a + 3:a + 7] = (1, 0, 0, 0)
            if kind == "lying":
                q[a + 3:a + 7] = H._quat_mul(H._axis_quat((0, 0, 1), math.degrees(g.uniform(-math.pi, math.pi))), H._axis_quat((0, 1, 0), 90.0))
            if kind == "none":
                q[a + 2] = -5.0
            sim.pan = 0.0
            for tilt in TILT:
                sim.tilt = tilt
                sim.cfg = clean                                # "seen" needs the same picture with and without the can
                F0 = extract_retina_v1(sim.render_rgb())[0]
                sim.cfg = camera
                img = sim.render_rgb()
                F, p = extract_retina_v1(img)
                U = fovea(np.rint(img.reshape(240, 2, 320, 2, 3).mean((1, 3))).astype(np.uint8), 48, True)      # as hexa_gen_even
                out.append((k, ("standing", "lying", "none").index(kind), TILT.index(tilt), F, p, F0, U))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100, help="scenes per process")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--u48", nargs="*", default=[])
    ap.add_argument("--sheet", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    P = places()
    with Pool(a.procs) as p:
        Q = [q for r in p.map(part, [(500 + i, a.n, P) for i in range(a.procs)]) for q in r]
    import torch
    torch.set_num_threads(4)
    from hexa_range_eval import load_enc
    k, kind, ti = (np.array([q[i] for q in Q]) for i in range(3))
    F, per = np.stack([q[3] for q in Q]), np.stack([q[4] for q in Q])
    head = np.stack([np.zeros(len(k)), np.array(TILT)[ti]], -1).astype(np.float32)
    hit = {}
    for n, s in (("v17s", 0), ("v18c", 1)):
        E, _ = load_enc(n, s)
        C = torch.nn.Linear(hp.LAT, 4)
        C.load_state_dict(torch.load(hp.enc_path(n, s), map_location="cpu")["cip_head"])
        with torch.no_grad():
            h, pos, v = E(torch.from_numpy(F), torch.from_numpy(per), torch.from_numpy(head))
            i = np.arange(len(k))
            hit[n + " pusher head"] = torch.sigmoid(C(h)).numpy()[i, k] >= .5
            pos, v = pos.numpy()[i, k], v.numpy()[i, k] > 0
        if n == "v18c":
            hit["v18c@1 position"] = v & (pos[:, 0] > .096) & (pos[:, 0] < .22) & (np.abs(pos[:, 1]) < .075)
    if a.u48:
        U, thr = torch.from_numpy(np.stack([q[6] for q in Q])), json.loads((ROOT / "results/hexa_lie_score.json").read_text())["nets"]
        for n in a.u48:
            ck = torch.load(hp.enc_path(*n.split("@")), map_location="cpu")
            E, C = hp.Encoder(), torch.nn.Linear(hp.LAT, 4)
            E.load_state_dict(ck["state_dict"]), C.load_state_dict(ck["cip_head"])
            E.eval()
            with torch.no_grad():
                z = torch.sigmoid(C(E.feats(U, torch.from_numpy(per), torch.from_numpy(head))[0])).numpy()
            q, t = z[np.arange(len(k)), k], np.array([thr[n]["standing"][c]["thr"] for c in COL])
            hit[n + " 0.5"], hit[n + " live thr"] = q >= .5, q >= t[k]
            hit[n + " other colours, live thr"] = ((z >= t) & (np.arange(4) != k[:, None])).any(1)
    G = np.stack([q[5] for q in Q]).astype(int).reshape(-1, 6, 3, 48, 48)                 # scene: standing 0/-10, lying 0/-10, none 0/-10
    seen = np.stack([(np.abs(G[:, 2 * j + t] - G[:, 4 + t]).max(1) > 20).mean((1, 2)) for j in range(2) for t in range(2)], 1)
    out = {"scenes": len(G)}
    for j, nm in enumerate(("standing", "lying", "none")):
        for t in range(2):
            m = (kind == j) & (ti == t)
            row = {n: round(100 * float(x[m].mean()), 1) for n, x in hit.items()}
            for n in a.u48:
                row[n + " by colour"] = {c: round(100 * float(hit[n + " live thr"][m & (k == i)].mean()), 1) for i, c in enumerate(COL)}
            row["v17s by colour"] = {c: round(100 * float(hit["v17s pusher head"][m & (k == i)].mean()), 1) for i, c in enumerate(COL)}
            if j < 2:
                z = seen[:, 2 * j + t]
                row["seen cells median"], row["practically unseen (<12 cells) %"] = round(2304 * float(np.median(z))), round(100 * float((z * 2304 < 12).mean()), 1)
            out[f"{nm} tilt {TILT[t]:.0f}"] = row
    for n, r in out.items():
        print(n, json.dumps(r))
    if a.sheet:
        from PIL import Image
        W = Image.new("RGB", (6 * 150, 4 * 150))
        for r in range(4):
            for c in range(6):
                W.paste(Image.fromarray(G[r * 7 % len(G), c].astype(np.uint8).transpose(1, 2, 0)).resize((146, 146), 0), (c * 150, r * 150))
        W.save(a.sheet)
    if a.out:
        Path(ROOT / a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
