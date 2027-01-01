import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "scripts"), str(Path(__file__).resolve().parents[1])]
import hexa_near_goal as G  # noqa: E402


def set_up(own, n=9):
    return {"own": np.tile(np.array([c in own for c in G.COL]), (n, 1)), "setup": np.zeros(n, int), "name": np.array(["BS1:x"] * n)}


def test_right_needs_the_colour_and_no_foreign_one_close_by():
    D, hit, pos = set_up(["green"]), np.zeros((9, 4), bool), np.full((9, 4, 2), .2)
    hit[:6, 1] = True
    assert G.count(D, hit, pos) == ({"BS1:x:green": 6}, [0, 9])
    hit[4:6, 3] = True                                  # yellow reported close by: these two pictures do not count
    assert G.count(D, hit, pos) == ({"BS1:x:green": 4}, [2, 9])
    pos[:, 3] = .5                                      # the same yellow far away is no matter
    assert G.count(D, hit, pos) == ({"BS1:x:green": 6}, [0, 9])


def test_partner_of_a_pair_is_not_foreign():
    D, hit, pos = set_up(["green", "yellow"]), np.ones((9, 4), bool), np.full((9, 4, 2), .2)
    hit[:, [0, 2]] = False
    assert G.count(D, hit, pos) == ({"BS1:x:green": 9, "BS1:x:yellow": 9}, [0, 0])


def test_sign_limits_of_the_plan():
    assert G.sign(5, 0) < .05 and G.sign(9, 2) < .05 and G.sign(8, 2) > .05
