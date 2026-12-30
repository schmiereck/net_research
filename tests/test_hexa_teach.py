"""Labels and rules of netresearch/hexa_teach.py (no HexaPush needed)."""
import math
from types import SimpleNamespace

import numpy as np

from netresearch.hexa_teach import FACTOR, Driver, compare, good_enough, masked_softmax, sign_p, soften, switch_of, nets_of


def test_soften_keeps_order_and_leaves_out_the_impossible():
    p = soften([np.inf, 10.0, 10.5, 30.0, np.inf, 11.0, 12.0])
    assert abs(p.sum() - 1) < 1e-6 and p[0] == p[4] == 0 and p.argmax() == 1
    assert abs(p[2] / p[1] - math.exp(-1)) < 1e-5 and p[3] < 1e-6


def test_masked_softmax():
    p = masked_softmax([5.0, 1.0, 1.0], np.array([False, True, True]))
    assert p.tolist() == [0.0, 0.5, 0.5]


def test_sign_test_against_known_values():
    assert sign_p(0, 0) == 1.0 and abs(sign_p(20, 5) - 0.0040773) < 1e-5 and sign_p(5, 20) == sign_p(20, 5) and sign_p(7, 7) == 1.0


def test_compare_counts_pairs():
    row = lambda solved, alone: {"solved": solved, "alone": alone, "marked_cm": 0.0 if solved else 9.0, "reward": 0.0, "steps": 1, "sec": 1.0}
    kinds = ("goal", "rail", "point", "grab")
    ref = {("avoid", i): row(i < 2, True) for i in range(10)} | {(k, 0): row(True, True) for k in kinds}
    new = {("avoid", i): row(i > 0, True) for i in range(10)} | {(k, 0): row(k != "rail", k != "rail") for k in kinds}
    r = compare({"new": new, "o2m_p1_s3": ref}, "new", "A")
    assert (r["avoid_solved"], r["won"], r["lost"], r["marked_over_5cm"]) == (9, 8, 1, 1) and r["others_points"] == -25.0 and FACTOR == 4.0


def test_switch_asks_the_student_only_near_a_marked_can():
    class Net:
        def __init__(self, a): self.a = a
        def act_greedy(self, obs, mask=None): return self.a
        def logits(self, obs): return np.eye(7)[self.a]
    class Teacher:
        def asked(self, s): return s.near
        def costs(self, s, mask): return np.array([np.inf, 3.0, 1.0, 9.0, 9.0, 9.0, 9.0], np.float32)
    d = Driver.__new__(Driver)
    d.by, d.base, d.net, d.label, d.teacher = "sw_x", Net(1), Net(4), True, Teacher()
    d.X, d.asked, d.calls, d.switches, d.last, d.matters = [], 0, 0, 0, None, lambda *a: False
    d.running, d.used, d.over = None, 0, False
    class Env: pass
    d.env, did = Env(), []
    for near in (False, True, True, False):
        d.env.stack = SimpleNamespace(near=near, order="a", no_progress_steps=0, rl=SimpleNamespace(obs_v2=None))
        did.append(d.act_greedy(np.zeros(46), np.ones(7, bool)))
    assert did == [1, 4, 4, 1] and (d.asked, d.switches, len(d.X)) == (2, 2, 4)
    assert [int(np.argmax(x[3])) for x in d.X] == [1, 2, 2, 1] and [bool(np.isfinite(x[4]).any()) for x in d.X] == [False, True, True, False]


def test_bar_of_the_second_attempt():
    r = {"avoid_solved": 60, "won": 40, "lost": 5, "p": 1e-6, "others_points": -3.0}
    assert good_enough(r) and not good_enough({**r, "avoid_solved": 59}) and not good_enough({**r, "others_points": -3.25}) and not good_enough({**r, "won": 5, "lost": 40})


def test_handover_lasts_until_the_order_ends():
    assert switch_of("sw_t2_r2") == ("t2_r2", math.inf, math.inf) and switch_of("sh20-60_t2_r2") == ("t2_r2", 20, 60) and switch_of("mix") is None
    act = lambda a: SimpleNamespace(act_greedy=lambda obs, mask=None: a)
    d = Driver.__new__(Driver)
    d.by, d.base, d.net, d.label, d.teacher = "sh20-3_x", act(1), act(4), False, SimpleNamespace(asked=lambda s: True)
    d.X, d.asked, d.calls, d.switches, d.last, d.running, d.used, d.over = [], 0, 0, 0, None, None, 0, False
    did = []
    for order, stuck in (("a", 0), ("a", 20), ("a", 0), ("b", 0), ("b", 0), ("b", 0), ("b", 0), ("b", 0), ("c", 0)):
        d.env = SimpleNamespace(stack=SimpleNamespace(order=order, no_progress_steps=stuck, rl=SimpleNamespace(obs_v2=None)))
        did.append(d.act_greedy(np.zeros(46), np.ones(7, bool)))
    assert did == [4, 1, 1, 4, 4, 4, 1, 1, 4] and d.asked == 5


def test_names_of_the_two_nets():
    assert nets_of("sh10-40_t2_r2@today") == ("today", "t2_r2") and nets_of("today") == ("o2m_p1_s3", "today") and nets_of("sw_x") == ("o2m_p1_s3", "x")
