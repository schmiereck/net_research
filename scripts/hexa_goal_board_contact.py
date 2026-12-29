"""What do the pusher wires do at a goal? (measurement 2026-12-29, nothing trained)
User 2026-12-29: the wires sit higher than the rails and never touch them; they do hit the goal boards (wood, A5) and hardly bend from the
front. In the simulator the boards are pictures only. Robot 27 cm from the end rail, heading for the goal, 14 x FORWARD, with and without a can,
boards without contact ("open", HexaPush da5d0ad; "now" in the stored result) / solid ("board", HexaPush from 4ac3c44 on). HexaPush is only imported. Live side: --live (HighLevel's live.pkl).
    HEXAPUSH_ROOT=... python scripts/hexa_goal_board_contact.py [--live]"""
import os, pickle, re, sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HP = Path(os.environ.get("HEXAPUSH_ROOT", Path(__file__).resolve().parents[2] / "HexaPush"))
sys.path.insert(0, str(HP))


def run(seed, can, solid, angle):
    import mujoco
    from sim import hexapush_sim as X
    if not hasattr(X, "_before"):
        X._before = X._walls_as_body

    def walls(xml):                                              # in the XML: MuJoCo leaves geoms without contact out of its search tree
        lines = X._before(xml).split("\n"); boards = [b for b in lines if re.search(r'name="goal_\d_board"', b)]; assert len(boards) == 2
        lines = [b for b in lines if b not in boards]; i = next(i for i, b in enumerate(lines) if '<body name="walls">' in b)
        return "\n".join(lines[:i + 1] + [re.sub(r'(contype|conaffinity)="\d"', rf'\1="{2 if solid else 0}"', b) for b in boards] + lines[i + 1:])
    X._walls_as_body = walls
    s = X.HexaPushSim(X.SimConfig(max_steps=10 ** 6, spec="sim_s1_v7", render=False,
                                  rand=X.Randomization(contact_slip=True, rail_live=True, distractors=(0, 0))), seed=seed)
    s.reset(0); m, d = s.model, s.data
    assert (m.geom("goal_1_board").contype[0] == 2) == solid
    x, y = X.TABLE_X - .27 * np.cos(angle), -.27 * np.sin(angle)
    for i, a in enumerate(s.can_adr):
        p = (x + .1355 * np.cos(angle), y + .1355 * np.sin(angle)) if can and i == 0 else (-.6 + .1 * i, -.3)
        d.qpos[a:a + 3] = *p, X.CAN_H / 2 + .001; d.qpos[a + 3:a + 7] = 1, 0, 0, 0
    d.qvel[:] = 0; s.set_robot_pose(x, y, angle); mujoco.mj_forward(m, d); near = 9.
    for _ in range(14):
        s.step(1); near = min(near, X.TABLE_X - abs(s.robot_pose()[0]))
    s.close(); return 100 * near


def live():
    near = defaultdict(dict)
    for i, r in enumerate(pickle.load(open(HP / "data/pose_diag_2026-12-29/live.pkl", "rb"))):
        for (x, y, w), ok, ins in zip(r["true"].astype(float), r["ok"], np.asarray(r["inside"])):
            gap = .75 - abs(x)
            if ok and np.cos(w) * np.sign(x) > .906 and gap < .30:
                hit = abs(y + gap * np.sin(w) / abs(np.cos(w)))  # where the middle axis meets the end rail; board +-10.5 cm, wire tips +-5 cm
                k = ("goal" if hit < .07 else "beside" if hit > .15 else "edge"), bool(ins.any()); near[k][i] = min(near[k].get(i, 9), gap)
    for k, v in sorted(near.items()):
        v = 100 * np.array([g for g in v.values() if g < .26])
        if len(v): print("live", k[0], "can" if k[1] else "no can", "runs", len(v), "closest cm, quartiles", np.quantile(v, (0, .25, .5, .75)).round(1))


if __name__ == "__main__":
    if "--live" in sys.argv:
        live()
    else:
        for can in (True, False):
            for solid in (False, True):
                v = [run(i, can, solid, np.radians(a)) for i, a in enumerate((-20, -14, -8, -3, 0, 3, 8, 14, 20, 0))]
                print("sim goal", "can" if can else "no can", "board" if solid else "open", "runs", len(v), "closest cm, quartiles", np.quantile(v, (0, .25, .5, .75)).round(1), flush=True)
