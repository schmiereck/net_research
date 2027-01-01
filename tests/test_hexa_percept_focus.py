import numpy as np
import torch

from netresearch import hexa_percept as hp


def live(n=400, seed=0):
    g = np.random.default_rng(seed)
    a = g.uniform(-0.4, 0.4, (n, 6))
    r = g.uniform(0.05, 1.0, (n, 6))
    pos = np.stack([r * np.cos(a), r * np.sin(a)], -1).astype(np.float32)
    cip = np.zeros((n, 4), bool)
    cip[:80, 0] = True
    return {"fov": g.integers(0, 255, (n, 3, 48, 48), dtype=np.uint8), "per": g.integers(0, 255, (n, 3, 16, 16), dtype=np.uint8),
            "head": np.zeros((n, 2), np.float32), "pos": pos, "vis": np.ones((n, 6), bool), "m": np.ones((n, 6), bool), "pm": np.ones((n, 6), bool),
            "cip": cip, "cip_m": np.ones((n, 4), bool), "series": np.full(n, "raw")}


def test_groups_hold_near_cans_outside_the_pusher_and_goals_behind_a_can():
    O = live()
    O["series"] = O["series"].astype("<U16")
    O["series"][-5:] = "near_goal_learn"
    O["pm"][-5:] = False                                   # standing pictures: place unknown, colour known
    O["vis"][-5:, 1:4] = False
    G = hp.focus_groups(O)
    assert len(G) == 6
    r = np.hypot(O["pos"][..., 0], O["pos"][..., 1])
    for k in range(4):
        run = G[k][G[k] < 395]
        assert ((r[run, k] >= .13) & (r[run, k] < .27) & ~O["cip"][run, k]).all()
    assert set(range(395, 400)) <= set(G[0]) and not set(range(395, 400)) & set(G[1])
    assert G[4].max() < 80 and G[5].max() < 80


def test_empty_groups_are_left_out_and_unlabelled_cans_do_not_count():
    O = live()
    O["cip"][:] = False
    O["m"][:, 2] = False
    assert len(hp.focus_groups(O)) == 3


def test_training_runs_with_focus_and_is_unchanged_without():
    O, D = live(), live(300, 1)
    f = lambda **k: hp.train(D, np.arange(300), 3, 0, O=O, ov_n=6, ov_w=.3, cam=True, **k).state_dict()
    a, b, c = f(), f(ov_focus=0.0), f(ov_focus=0.5)
    assert all(torch.equal(a[k], b[k]) for k in a)
    assert any(not torch.equal(a[k], c[k]) for k in a)
