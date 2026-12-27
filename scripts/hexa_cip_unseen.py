"""Pusher nets v17sfyc against v17s on live runs neither has seen (question of HighLevel 2026-12-27): stored 48x48
pictures only, local, no training. Runs after the last A/B (stamp > --after), all driven with v17s.

Per step with a colour ordered (GRAB / TRANSPORT) and overhead truth: the vote of the live rule (HexaPush
robot/capture.capture_vote with profile robot_v1) for the ordered colour, with the recorded pixel bit and the net's p.
Grab: 3 of 8 votes / strong pixel bit / 2 head votes (robot/capture.CaptureVote), run open loop for both nets from the
start of a search / capture stretch until it fires, whatever the live phase did meanwhile; false grab = can not in the
pusher within +-1 step and more than 15 cm from the pusher centre (0.13 m ahead of the robot centre).

    python scripts/hexa_cip_unseen.py --out results/hexa_cip_unseen.json
"""
import argparse
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT.parent / "HexaPush")]
from hexa_cip_tune import latents  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402
from robot.capture import CaptureParams, CaptureVote, capture_vote  # noqa: E402

EP = ROOT.parent / "HexaPush" / "data" / "episodes" / "live_fsm"
COL = ["red", "green", "blue", "yellow"]
PROF = json.load(open(ROOT.parent / "HexaPush" / "profiles" / "robot_v1.json", encoding="utf8"))["live"]
GATE = tuple(int(x) for x in PROF["capture_pixel_gate_colors"].split(","))
PAR = CaptureParams(window=PROF["capture_window"], votes=PROF["capture_votes"], pixel_gate=PROF["capture_pixel_gate"],
                    gate_colors=GATE, head_needs_pixel=PROF["capture_head_needs_pixel"],
                    head_votes=PROF["capture_head_votes"], pixel_strong=PROF["capture_pixel_strong"],
                    pixel_strong_maxdist=PROF["capture_pixel_strong_maxdist"])
OFF = ("release", "reback", "home", "home_face", "done", "")
AHEAD = 0.13


def net(tag):
    ck = torch.load(hp.enc_path(tag, 0), map_location="cpu")
    E = hp.Encoder()
    E.load_state_dict(ck["state_dict"])
    E.eval()
    C = torch.nn.Linear(hp.LAT, 4)
    C.load_state_dict(ck["cip_head"])
    return E, C


def p_of(E, C, D):
    d = dict(D)
    if E.cam_frame:
        d["head"] = hp.live_head(D["head"])
    with torch.no_grad():
        return torch.sigmoid(C(latents(E, d))).numpy()


def ordered(z):
    """Ordered colour per step: the last GRAB at or before the running command, -1 outside GRAB / TRANSPORT."""
    tx = [str(t) for t in z["cmd_texts"]]
    ci = z["cmd_index"].astype(int)
    if len(tx) == 1 and "GRAB" not in tx[0]:
        return np.full(len(ci), int(z["safety_target_can"]))
    tc, cur = [], -1
    for t in tx:
        m = re.search(r"<GRAB <can (\w+)", t)
        if m:
            cur = COL.index(m.group(1)) if m.group(1) in COL else -1
        tc.append(cur if ("<GRAB" in t or "<TRANSPORT" in t) else -1)
    return np.array([tc[i] if 0 <= i < len(tc) else -1 for i in ci])


def grabs(p, z, tc, ok, in_p, dist):
    """First firing of the grab window per search / capture stretch -> list (colour, first true step, fire step, kind)."""
    ph = [str(x) for x in z["stack_phase"]]
    pix = (z["safety_bits"].astype(int) >> 2) & 1
    code = z["code_v0_raw"].astype(int)
    out, v, first, fired, last, seg, prev_push = [], None, None, True, None, False, False
    ex = SimpleNamespace(phase="capture", _reback_left=0)

    def close():
        if seg and not fired and first is not None:
            out.append((last, first, None, "none"))
    for t in range(len(tc)):
        k = int(tc[t])
        push = ph[t] == "rl_push" or ph[t].startswith("push")
        if k < 0 or ph[t] in OFF:
            close()
            seg = False
            continue
        if not seg or k != last or (not push and prev_push):
            close()
            if push:                     # stretch begins while pushing (no search seen): nothing to grab
                seg, last, prev_push = False, k, push
                continue
            v, first, fired, seg = CaptureVote(PAR), None, False, True
        last, prev_push = k, push
        if fired:
            continue
        if first is None and ok[t] and in_p[t, k]:
            first = t
        if v.step(bool(pix[t]), p[t], k, 0.5, int(code[t]), ex, ""):
            fired = True
            near = in_p[max(t - 1, 0):t + 2, k].any()
            kind = "ok" if near else "unknown" if not ok[t] or not np.isfinite(dist[t, k]) else \
                "false" if dist[t, k] > 0.15 else "early"
            out.append((k, first, t, kind))
    close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--after", type=int, default=1798025531)
    ap.add_argument("--until", type=int, default=1798369733, help="last run of the 65 reported on 2026-12-27")
    ap.add_argument("--tags", nargs=2, default=["v17s", "v17sfyc"])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    torch.set_num_threads(4)
    N = {t: net(t) for t in a.tags}
    S = {k: [] for k in ("run", "k", "cip", "pix", "straight", "stop")}
    P = {t: [] for t in a.tags}
    G = {t: [] for t in a.tags}
    chk, runs = [], 0
    for f in sorted(EP.glob("live_fsm_live_*.npz")):
        s = int(f.stem.split("_")[-1])
        if s <= a.after or s > a.until:
            continue
        z = np.load(f, allow_pickle=True)
        if "learned_cip_p" not in z.files or "gt_can_in_pusher" not in z.files:
            continue
        runs += 1
        z = {k: z[k] for k in z.files}
        D = {"fov": z["fovea_rgb"], "per": z["periph_rgb"],
             "head": np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32)}
        p = {t: p_of(*N[t], D) for t in a.tags}
        r = z["learned_cip_p"]
        m = np.isfinite(r).all(1)
        if m.any() and str(z["cip_encoder"]) == a.tags[0]:
            chk.append(np.abs(p[a.tags[0]][m] - r[m]).max(1))
        tc = ordered(z)
        in_p = z["gt_can_in_pusher"].astype(bool)
        ok = z["gt_valid"].astype(bool) & (np.abs(z["gt_dt_ms"]) <= 150)
        pose = z["gt_robot_xy_yaw"]
        c = np.stack([pose[:, 0] + AHEAD * np.cos(pose[:, 2]), pose[:, 1] + AHEAD * np.sin(pose[:, 2])], -1)
        dist = np.linalg.norm(z["gt_cans_xy"] - c[:, None], axis=-1)
        dist[~z["gt_cans_valid"].astype(bool)] = np.nan
        phs = z["stack_phase"].astype(str)
        for t in np.flatnonzero(ok & (tc >= 0) & ~np.isin(phs, OFF)):
            k = int(tc[t])
            if not in_p[t, k] and not np.isfinite(dist[t, k]):
                continue                 # truth unknown
            S["run"].append(s); S["k"].append(k); S["cip"].append(in_p[t, k])
            S["pix"].append((int(z["safety_bits"][t]) >> 2) & 1)
            S["straight"].append(abs(z["head_pan_deg"][t]) < 2)
            S["stop"].append(np.isfinite(dist[t, k]) and dist[t, k] < 0.15)
            for n in a.tags:
                P[n].append(p[n][t])
        for n in a.tags:
            G[n] += [(s,) + g for g in grabs(p[n], z, tc, ok, in_p, dist)]
    S = {k: np.array(v) for k, v in S.items()}
    cip, k = S["cip"].astype(bool), S["k"]
    V, Q = {}, {}
    for n in a.tags:
        pn = np.array(P[n])
        V[n] = np.array([capture_vote(bool(x), q, int(c), 0.5, PAR.pixel_gate if int(c) in GATE else None,
                                      head_needs_pixel=PAR.head_needs_pixel and int(c) in GATE)[0]
                         for x, q, c in zip(S["pix"], pn, k)])
        Q[n] = pn[np.arange(len(k)), k]
    chk = np.concatenate(chk)
    res = {"runs": runs, "steps": len(k), "recorded_v17s_absdiff_median_p99": [float(np.median(chk)), float(np.quantile(chk, .99))]}
    A, B = a.tags
    rng = np.random.default_rng(0)
    for c in range(4):
        i, j = (k == c) & cip, (k == c) & ~cip
        row = {"n_in": int(i.sum()), "runs_in": len(set(S["run"][i])), "n_out": int(j.sum()), "pix_in": float(S["pix"][i].mean())}
        for n in a.tags:
            row[n] = {"vote_in": float(V[n][i].mean()), "vote_out": float(V[n][j].mean()),
                      "vote_out_over15": float(V[n][j & ~S["stop"].astype(bool)].mean()),
                      "p.1_in": float((Q[n][i] >= .1).mean()), "p.5_in": float((Q[n][i] >= .5).mean()),
                      "p.5_in_straight": float((Q[n][i & S["straight"]] >= .5).mean()),
                      "p.1_out": float((Q[n][j] >= .1).mean()), "p.5_out": float((Q[n][j] >= .5).mean())}
        u = sorted(set(S["run"][i]))
        d = np.array([[V[B][i & (S["run"] == r)].sum() - V[A][i & (S["run"] == r)].sum(), (i & (S["run"] == r)).sum()] for r in u])
        bs = [(lambda q: q[:, 0].sum() / q[:, 1].sum())(d[rng.integers(0, len(u), len(u))]) for _ in range(2000)]
        row["gain"] = float(d[:, 0].sum() / d[:, 1].sum())
        row["gain_ci95_runs"] = [float(np.quantile(bs, .025)), float(np.quantile(bs, .975))]
        row["runs_better_worse"] = [int((d[:, 0] > 0).sum()), int((d[:, 0] < 0).sum())]
        for n in a.tags:
            g = [x for x in G[n] if x[1] == c]
            dl = [x[3] - x[2] for x in g if x[4] == "ok" and x[2] is not None]
            row[n]["grabs"] = {q: sum(x[4] == q for x in g) for q in ("ok", "early", "false", "unknown", "none")}
            row[n]["delay_median_p90"] = [float(np.median(dl)), float(np.quantile(dl, .9))] if dl else None
            row[n]["false_list"] = [list(map(lambda q: None if q is None else int(q), x[:4])) for x in g if x[4] == "false"]
        res[COL[c]] = row
    print(json.dumps(res, indent=1))
    if a.out:
        json.dump(res, open(ROOT / a.out, "w", encoding="utf8"), indent=1)


if __name__ == "__main__":
    main()
