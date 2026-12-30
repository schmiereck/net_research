"""Labels and rules of netresearch/hexa_teach.py (no HexaPush needed)."""
import math

import numpy as np

from netresearch.hexa_teach import FACTOR, compare, masked_softmax, sign_p, soften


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
