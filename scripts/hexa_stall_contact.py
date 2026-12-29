"""Why does the simulated robot stand still at a rail more often than its own rule says? (measurement 2026-12-29, nothing trained)
Robot 27 cm from a rail, facing it, 12 x FORWARD with rail_live and contact_slip as in the acceptance and in RLPushEnvV2; with a can in the
pusher and without. Three worlds, same random numbers: as it is; the pusher's stiff wires pass through the rails; the same but nothing at all
touches the rails except the cans. HexaPush is only imported, not changed.
The stored result is from HexaPush 9a31746. From da5d0ad on the wires miss the rails anyway: there as_it_is is the corrected simulator.
    HEXAPUSH_ROOT=... python scripts/hexa_stall_contact.py --out results/hexa_stall_contact.json"""
import argparse, json, os, sys
from pathlib import Path

import numpy as np

HP = Path(os.environ.get("HEXAPUSH_ROOT", Path(__file__).resolve().parents[2] / "HexaPush"))
sys.path.insert(0, str(HP))
import mujoco  # noqa: E402
from sim import hexapush_sim as X  # noqa: E402

WALLS = ("wall_n", "wall_s", "wall_w", "wall_e")


def rule(gap, face, long_side):
    """Share of standstill the simulator's table asks for; since da5d0ad it has one more level, by the angle to the rail."""
    t = X.RAIL_STAND[int(face >= X.RAIL_STEEP)] if hasattr(X, "RAIL_STEEP") else X.RAIL_STAND
    return float(np.interp(gap, X.RAIL_GAP, t[int(long_side)]))


def run(seed, can, world, angle, long_side):
    R = X.Randomization(contact_slip=True, rail_live=True)
    s = X.HexaPushSim(X.SimConfig(max_steps=10 ** 6, spec="sim_s1_v7", render=False, rand=R), seed=seed)
    s.reset(0); m, d = s.model, s.data
    cans = {m.body(f"can_{i}").id for i in range(4)}; w = [m.geom(n).id for n in WALLS]; base = m.body("base").id
    if world != "as_it_is":
        for g in range(m.ngeom):                                 # wires (or the whole robot) meet the cans only through bit 4
            b = m.geom_bodyid[g]
            if b in cans and m.geom_contype[g]:
                m.geom_contype[g] |= 4; m.geom_conaffinity[g] |= 4
            if b == base and m.geom_contype[g] and (world == "nothing_touches" or m.geom(g).name.startswith("wire")):
                m.geom_contype[g] = m.geom_conaffinity[g] = 4
    y0 = X.TABLE_Y - .27 if long_side else 0.0
    x0, yaw = (0.0, np.pi / 2 + angle) if long_side else (X.TABLE_X - .27, angle)
    if not long_side:
        y0 = .22                                                 # beside the goal
    for i, a in enumerate(s.can_adr):
        p = (x0 + .1355 * np.cos(yaw), y0 + .1355 * np.sin(yaw)) if can and i == 0 else (-.6 + .1 * i, -.3)
        d.qpos[a:a + 3] = *p, X.CAN_H / 2 + .001; d.qpos[a + 3:a + 7] = 1, 0, 0, 0
    d.qvel[:] = 0; s.set_robot_pose(x0, y0, yaw); mujoco.mj_forward(m, d)
    out = []
    for _ in range(12):
        x, y, th = s.robot_pose(); gap = X.TABLE_Y - y if long_side else X.TABLE_X - x
        s.step(1); q = s.robot_pose()
        hit = {m.geom(int(g)).name for c in d.contact[:d.ncon] for g in c.geom if any(int(h) in w for h in c.geom) and m.geom_bodyid[int(g)] == base}
        out.append((gap, rule(gap, float(np.sin(th) if long_side else np.cos(th)), long_side), 1000 * float(np.cos(th) * (q[0] - x) + np.sin(th) * (q[1] - y)), bool(hit), bool(s.can_in_pusher().any())))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="results/hexa_stall_contact.json"); ap.add_argument("--n", type=int, default=60)
    a = ap.parse_args(); res = {}
    for can in (True, False):
        for world in ("as_it_is", "wires_pass", "nothing_touches"):
            rng = np.random.default_rng(5); rows, last = [], []
            for i in range(a.n):
                r = run(i, can, world, float(np.radians(rng.uniform(-25, 25))), bool(i % 2)); last.append(r[-1][0]); rows += r
            A = np.array(rows, float); key = f"{'can' if can else 'no_can'}/{world}"
            res[key] = {"closest_cm_quartiles": [round(100 * float(v), 1) for v in np.quantile(last, (0, .25, .5, .75))]}
            for lo, hi in ((0, .15), (.15, .185), (.185, .22), (.22, .28)):
                k = (A[:, 0] >= lo) & (A[:, 0] < hi)
                if k.sum() >= 15:
                    res[key][f"gap {100 * lo:.0f}-{100 * hi:.1f} cm"] = {"n": int(k.sum()), "rule%": round(100 * A[k, 1].mean()), "under_10mm%": round(100 * float((A[k, 2] < 10).mean())), "robot_touches_rail%": round(100 * A[k, 3].mean())}
            print(key, json.dumps(res[key]), flush=True)
            Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
