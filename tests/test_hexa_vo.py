"""netresearch/hexa_vo.py on a made-up room (random texture on a cylinder), where the turn is known exactly.
python -m pytest tests/test_hexa_vo.py   (needs cv2, else only the degraded mode is tested)"""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "netresearch"))       # not the package: that needs torch
import hexa_vo as V  # noqa: E402


def room():
    cv2 = pytest.importorskip("cv2")
    g = np.random.default_rng(0)
    a = sum(cv2.resize(g.random((90 // k, 720 // k)).astype(np.float32), (2880, 360), interpolation=cv2.INTER_CUBIC) for k in (1, 3, 9))
    return ((a - a.min()) / (a.max() - a.min()) * 255).astype(np.uint8)


def look(room, yaw, pan=0.0, tilt=0.0):
    """picture 320x240 of the cylinder room (8 px per deg), camera at body yaw + pan"""
    import cv2
    f, p = 120 / math.tan(math.radians(V.FOVY / 2)), math.radians(V.PITCH + tilt)
    v, u = np.mgrid[0:240, 0:320]
    x, y = -(u - 159.5) / f, -(v - 119.5) / f
    fwd, up = math.cos(p) - y * math.sin(p), math.sin(p) + y * math.cos(p)
    az, el = np.degrees(np.arctan2(x, fwd)) + yaw + pan, np.degrees(np.arctan2(up, np.hypot(x, fwd)))
    g = cv2.remap(room, ((-az % 360) * 8).astype(np.float32), (180 - el * 5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return np.repeat(g[..., None], 3, 2)


def test_turns_are_measured():
    R, vo = room(), V.TurnVO()
    assert not vo.step(look(R, 0)).valid                    # nothing to compare with yet
    yaw = 0.0
    for d in (16.0, -16.0, 0.0, 3.0, 22.0, -7.0):
        yaw += d
        r = vo.step(look(R, yaw), prior_deg=99.0)           # the prior must not matter where the picture speaks
        assert r.valid and r.back == 1 and abs(r.delta_yaw_deg - d) < 0.7, (d, r)


def test_blind_picture_uses_prior_then_older_picture_corrects_it():
    R, vo = room(), V.TurnVO()
    vo.step(look(R, 0))
    blind = vo.step(np.full((240, 320, 3), 128, np.uint8), prior_deg=5.0)
    assert not blind.valid and blind.delta_yaw_deg == 5.0
    r = vo.step(look(R, 10.0))                              # truly 10 deg since picture 0, 5 already believed
    assert r.valid and r.back == 2 and abs(r.delta_yaw_deg - 5.0) < 0.7


def test_moved_head_is_marked():
    R, vo = room(), V.TurnVO()
    vo.step(look(R, 0))
    r = vo.step(look(R, 8.0, pan=7.0), pan_deg=7.0, prior_deg=5.0)
    assert r.head_moved and not r.valid and r.delta_yaw_deg == 5.0 and abs(r.raw_yaw_deg - 8.0) < 0.7


def test_no_phantom_jump_after_a_moved_head():
    """found by antigravity: the caller books the prior at the invalid step, so a later look back must count from there"""
    R, vo = room(), V.TurnVO()
    vo.step(look(R, 0))
    booked = vo.step(look(R, 8.0, pan=7.0), pan_deg=7.0, prior_deg=5.0).delta_yaw_deg
    r = vo.step(look(R, 8.0), prior_deg=0.0)                # head back: only the picture before the last one fits
    assert r.valid and r.back == 2 and abs(booked + r.delta_yaw_deg - 8.0) < 0.7


def test_no_phantom_jump_when_the_gyro_leads():
    R, vo = room(), V.TurnVO()
    vo.step(look(R, 0))
    blind = np.full((240, 320, 3), 128, np.uint8)
    vo.step(blind, prior_deg=5.0)
    r = vo.step(look(R, 10.0), applied_deg=9.0)             # the caller booked 9, not the prior
    assert r.valid and r.back == 2 and abs(r.delta_yaw_deg - 1.0) < 0.7


def test_without_opencv(monkeypatch):
    monkeypatch.setattr(V, "cv2", None)
    r = V.TurnVO().step(np.zeros((240, 320, 3), np.uint8), prior_deg=3.0)
    assert not r.valid and r.n_matches == 0 and r.delta_yaw_deg == 3.0
