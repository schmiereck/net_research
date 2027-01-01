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


def test_flip_counts_a_set_up_as_one_block():
    ref = {f"s{i}:{c}": 3 for i in range(36) for c in ("red", "green")}
    one = {k: 9 if k.startswith("s0:") else v for k, v in ref.items()}              # both cans of one set-up: no proof
    five = {k: 9 if k.split(":")[0] in ("s0", "s1", "s2", "s3", "s4") else v for k, v in ref.items()}
    assert G.flip(ref, ref) == 1.0 and G.flip(ref, one) > .4 and .02 < G.flip(ref, five) < .045
