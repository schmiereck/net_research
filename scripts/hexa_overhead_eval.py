"""Score encoders on live frames with overhead-camera truth (scripts/hexa_overhead_export.py): per run and object,
visibility recall / false-alarm rate on labelled frames (threshold 0.5), and for frames where the object is in view
and seen: median signed distance error (read - true) and median position error, with the goals split by true distance.

    python scripts/hexa_overhead_eval.py v8live v9live_t --runs 47 50

--pn prints the four numbers the home controller needs (ProveNet, 2026-12-08), per selected series (--series):
  1 B 0.90: true distance to goal B at the first frame of a run where B is read as seen and nearer than 0.90 m
            (distance bin 3 -> 2 of code h0); median over runs, target 0.90;
  2 A 0.40: same for goal A and 0.40 m (bin 0), target 0.40;
  3 bearing: median |read - true bearing| of A and of B over frames where the goal is in view and read as seen;
  4 B false alarms: share of frames with B out of view that read B as seen.
The task-0 runs mostly start already within 0.90 m of B (first valid frame 0.47-0.88 m), so the run-wise crossing
1 mostly measures the start distance; the frame-wise switch point is the better number:
  1f / 2f: the true distance t* at which the reading switches bin (frames with the goal in view and read as seen,
           true distance within +-0.25 m of the boundary; t* = the threshold on the true distance that best agrees
           with "read < boundary"), plus the share of those frames in the right bin.
With a phase field (export after 2026-12-08, real_overhead_v2p.npz) also the home phase alone (ProveNet's count
start): B0.90h = run-wise first crossing within phase == "home" after the turn (the home phase often starts near
B; the robot then walks to its turning point before goal A, 0.95-1.12 m from B, and back; frames from the farthest
point on), confirmed by two read frames in a row, B0.90hf = the frame-wise switch point on home-phase frames.
Frame-wise also: median signed distance error of B for true 0.75-1.05 m (around the 0.90 boundary). Scans stand
still, so the run-wise crossing (1, 2) is only computed for driving runs.

    python scripts/hexa_overhead_eval.py v8live v10_f1 --data real_overhead_v2.npz --series s1 scan_day --pn

--cip (v13, export real_overhead_v5.npz with fields cip / cip_m / safety): "target can in the pusher" per series
group, on frames with a trusted label for the target can (task // 2): recall with the head up, the head down
(tilt < -5) and at the border (target can within 0.10 m of the table edge, half inner size 0.75 x 0.40), and the
false-alarm rate (target can not in the pusher), for three readers: the encoder's pusher head (p >= thr from the
checkpoint), ProveNet's pixel rule (safety bit 2, as logged live) and code v0 of the same encoder ("target visible
and distance bin 0", bits 0 and 4-5).

    python scripts/hexa_overhead_eval.py v13_f1 --data real_overhead_v5.npz --series s13 --cip
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netresearch.hexa_percept import LAT, Encoder, enc_path, share_dir  # noqa: E402

NAMES = ["red", "green", "blue", "yellow", "A", "B"]


@torch.no_grad()
def read(tag, d):
    E = Encoder()
    E.load_state_dict(torch.load(enc_path(tag, 0), map_location="cpu")["state_dict"])
    E.eval()
    _, pos, vl = E(torch.from_numpy(d["fov"]), torch.from_numpy(d["per"]), torch.from_numpy(d["head"]))
    return pos.numpy(), torch.sigmoid(vl).numpy()


@torch.no_grad()
def read_cip(tag, d):
    """-> p [N,4] of the pusher head (None without it), thr."""
    ck = torch.load(enc_path(tag, 0), map_location="cpu")
    if "cip_head" not in ck:
        return None, None
    E = Encoder()
    E.load_state_dict(ck["state_dict"])
    E.eval()
    C = torch.nn.Linear(LAT, 4)
    C.load_state_dict(ck["cip_head"])
    out = []
    for j in range(0, len(d["fov"]), 2048):
        h, _, _ = E(torch.from_numpy(d["fov"][j:j + 2048]), torch.from_numpy(d["per"][j:j + 2048]), torch.from_numpy(d["head"][j:j + 2048]))
        out.append(torch.sigmoid(C(h)).numpy())
    return np.concatenate(out), float(ck.get("cip_thr", 0.5))


def cip_scores(d, k, pos, vis, p, thr):
    """Pusher-bit numbers on the frames k (see module doc)."""
    from netresearch.hexa_code import code_v0
    n = np.arange(len(d["task"]))
    tc = np.clip(d["task"], 0, None) // 2
    y, m = d["cip"][n, tc], d["cip_m"][n, tc] & k & (d["task"] >= 0)
    down = d["head"][:, 1] < -5
    ca = d["cans_abs"][n, tc]
    border = (np.minimum(0.75 - np.abs(ca[:, 0]), 0.40 - np.abs(ca[:, 1])) < 0.10) & np.isfinite(ca).all(-1)
    readers = {"pix": ((d["safety"] >> 2) & 1).astype(bool)}      # as logged live (safety_v2.2 before 2026-12-09)
    import os
    sys.path.insert(0, os.environ.get("HEXAPUSH_DIR", r"C:\Users\thomas\Projekte\HexaPush"))
    from sim.safety_detector import compute_safety_bits_v1          # current pixel rule (safety_v2.3), per frame
    readers["pix23"] = np.array([bool((compute_safety_bits_v1(d["fov"][i], d["per"][i], float(d["head"][i, 0]),
                                                               float(d["head"][i, 1]))[0] >> 2) & 1) if m[i] else False for i in n])
    code = np.array([code_v0(pos[i], vis[i], float(d["head"][i, 0]), int(tc[i]), int(max(d["task"][i], 0)) % 2) if m[i] else 0
                     for i in n])
    readers["code"] = ((code & 1) == 1) & (((code >> 4) & 3) == 0)
    if p is not None:
        readers["head"] = p[n, tc] >= thr
    out = {}
    for name, r in readers.items():
        row = {}
        for sub, sel in (("up", ~down), ("down", down), ("border", border)):
            q = m & y & sel
            row[sub] = (round(float(r[q].mean()), 2), int(q.sum())) if q.any() else None
        q = m & ~y
        row["fa"] = (round(float(r[q].mean()), 3), int(q.sum())) if q.any() else None
        out[name] = row
    return out


def pn(d, k, pos, vis):
    """The four controller numbers on the frames k (see module doc)."""
    out = {}
    runs = [r for r in dict.fromkeys(d["run"][k].tolist()) if not r.startswith("scan")]
    for o, lim, name in ((5, 0.90, "B0.90"), (4, 0.40, "A0.40")):
        xs = []
        for r in runs:
            j = np.flatnonzero(k & (d["run"] == r))
            hit = (vis[j, o] > 0.5) & (np.linalg.norm(pos[j, o], axis=-1) < lim)
            if hit.any():
                xs.append(float(np.linalg.norm(d["pos"][j[np.argmax(hit)], o])))
        out[name] = (round(float(np.median(xs)), 3) if xs else None, len(xs))
    if "phase" in d:
        xs = []
        for r in runs:
            j = np.flatnonzero(k & (d["run"] == r) & (d["phase"] == "home"))
            if not len(j):
                continue
            j = j[np.argmax(np.linalg.norm(d["pos"][j, 5], axis=-1)):]     # after the turn (farthest point from B)
            hit = (vis[j, 5] > 0.5) & (np.linalg.norm(pos[j, 5], axis=-1) < 0.90)
            hit2 = hit[1:] & hit[:-1]                          # two frames in a row, as the controller confirms
            if hit2.any():
                xs.append(float(np.linalg.norm(d["pos"][j[np.argmax(hit2) + 1], 5])))
        out["B0.90h"] = (round(float(np.median(xs)), 3) if xs else None, len(xs))
    home = (d["phase"] == "home") if "phase" in d else np.zeros(len(k), bool)
    for o, lim, name, kk in ((5, 0.90, "B0.90f", k), (4, 0.40, "A0.40f", k), (5, 0.90, "B0.90hf", k & home)):
        sv = kk & d["vis"][:, o] & (vis[:, o] > 0.5)
        tr = np.linalg.norm(d["pos"][:, o], axis=-1)
        w = sv & (np.abs(tr - lim) <= 0.25)
        if w.sum() >= 5:
            rn = np.linalg.norm(pos[w, o], axis=-1) < lim
            grid = np.arange(lim - 0.25, lim + 0.2501, 0.01)
            agree = [((tr[w] < t) == rn).mean() for t in grid]
            out[name] = (round(float(grid[int(np.argmax(agree))]), 2), round(float(((tr[w] < lim) == rn).mean()), 2), int(w.sum()))
    for o, name in ((4, "A"), (5, "B")):
        sv = k & d["vis"][:, o] & (vis[:, o] > 0.5)
        tb = np.degrees(np.arctan2(d["pos"][sv, o, 1], d["pos"][sv, o, 0]))
        rb = np.degrees(np.arctan2(pos[sv, o, 1], pos[sv, o, 0]))
        e = (rb - tb + 180) % 360 - 180
        out["bear_" + name] = (round(float(np.median(np.abs(e))), 1), round(float(np.median(e)), 1), int(sv.sum())) if sv.any() else None
    nv = k & ~d["vis"][:, 5]
    out["B_fa"] = (round(float((vis[nv, 5] > 0.5).mean()), 3), int(nv.sum()))
    if "edge" in d:                          # without the frames where B sits at the side edge of the view
        nc = nv & ~d["edge"][:, 5]
        out["B_fa_core"] = (round(float((vis[nc, 5] > 0.5).mean()), 3), int(nc.sum()))
    sv = k & d["vis"][:, 5] & (vis[:, 5] > 0.5)
    tr = np.linalg.norm(d["pos"][:, 5], axis=-1)
    b = sv & (tr >= 0.75) & (tr < 1.05)
    out["B_err_0.75-1.05"] = (round(float(np.median(np.linalg.norm(pos[b, 5], axis=-1) - tr[b])) * 100, 1), int(b.sum())) if b.any() else None
    out["B_rec"] = round(float((vis[k & d["vis"][:, 5], 5] > 0.5).mean()), 3)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("encoders", nargs="+")
    ap.add_argument("--data", default="real_overhead_v1.npz")
    ap.add_argument("--runs", nargs="*", default=None)
    ap.add_argument("--series", nargs="*", default=None, help="v2 data: series to score (s1..s4, scan_on, scan_day)")
    ap.add_argument("--pn", action="store_true", help="only the four controller numbers, per series")
    ap.add_argument("--cip", action="store_true", help="target can in the pusher: head / pixel rule / code v0, per series")
    a = ap.parse_args()
    d = dict(np.load(share_dir() / a.data))
    if a.cip:
        for tag in a.encoders:
            pos, vis = read(tag, d)
            p, thr = read_cip(tag, d)
            for se in a.series or sorted(set(d["series"].tolist())):
                print(tag, se, cip_scores(d, np.isin(d["series"], se.split("+")), pos, vis, p, thr), flush=True)
        return
    if a.pn:
        for tag in a.encoders:
            pos, vis = read(tag, d)
            for se in a.series or sorted(set(d["series"].tolist())):
                print(tag, se, pn(d, np.isin(d["series"], se.split("+")), pos, vis), flush=True)   # s5+s6 = group
        return
    if a.series:
        a.runs = sorted(set(d["run"][np.isin(d["series"], a.series)].tolist()))
    runs = a.runs or sorted(set(d["run"].tolist()))
    for tag in a.encoders:
        pos, vis = read(tag, d)
        print("==", tag)
        for run in runs + ["all"]:
            k = np.isin(d["run"], runs) if run == "all" else d["run"] == run
            parts = []
            for o in range(6):
                m, v, s = d["m"][k, o], d["vis"][k, o], vis[k, o] > 0.5
                pv, nv = m & v, m & ~v
                if not m.any():
                    continue
                txt = f"{NAMES[o]} rec {s[pv].mean():.2f}({pv.sum()})" if pv.any() else f"{NAMES[o]} rec -"
                txt += f" fa {s[nv].mean():.2f}({nv.sum()})" if nv.any() else ""
                sv = pv & s
                if sv.sum() >= 3:
                    tr = np.linalg.norm(d["pos"][k, o][sv], axis=-1)
                    rd = np.linalg.norm(pos[k, o][sv], axis=-1)
                    pe = np.linalg.norm(pos[k, o][sv] - d["pos"][k, o][sv], axis=-1)
                    txt += f" dist {np.median(rd - tr) * 100:+.1f}cm pos {np.median(pe) * 100:.1f}cm"
                    if o == 5:
                        b = (tr >= 0.4) & (tr < 0.6)
                        if b.any():
                            txt += f" [0.4-0.6m {np.median(rd[b] - tr[b]) * 100:+.1f}cm n={b.sum()}]"
                parts.append(txt)
            print(f"  run {run:>4}: " + " | ".join(parts))


if __name__ == "__main__":
    main()
