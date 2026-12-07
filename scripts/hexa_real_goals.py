"""Goal perception on real RaspClaws frames, scored against ProveNet's hand labels from the episode videos.
Runs 31-33 (ProveNet 2026-12-06, live_labels_r31_r33.json): whole episode incl. capture, two failed captures.

Labels: runs 15 / 16 (ProveNet 2026-12-05, written here) and HexaPush data/labels/live_labels_r17_r30.json (runs 17, 18,
25, 27, 29, 30; home phase). A = checkerboard (goal 0), B = concentric target (goal 1); a frame range lists which board
is visible ('none' = neither). Partially visible boards count as visible; run 16's 'edge' range is left out.
Score per encoder, per run and in total: recall (vis > 0.5 where the board is visible) and false positives (vis > 0.5
where it is not).

    .venv/Scripts/python.exe scripts/hexa_real_goals.py v5scene_aug v6real_aug [--runs 27 29 30]
"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netresearch.hexa_code import Reader  # noqa: E402
from netresearch.hexa_world import HEXAPUSH  # noqa: E402

EP = HEXAPUSH / "data" / "episodes" / "live_fsm"
LABELS = sorted((f, HEXAPUSH / "data" / "episodes" / ("live_scan" if "scan" in f.name else "live_fsm"))
                for f in (HEXAPUSH / "data" / "labels").glob("live_labels_*.json"))
SCAN = "live_labels_scan"          # run ids of the scan file are names (p1, can_red_pusher_centre, walk1, ...)
OLD = {"16": ("live_fsm_live_task0_1796456120",), "15": ("live_fsm_live_task0_1796455467",)}


def old_labels():
    """Runs 15 / 16 as (episode, [(frame, A visible, B visible)])."""
    segs = {"16": [(0, 17, False, True), (22, 46, False, False), (47, 52, True, False), (53, 119, False, False)],
            "15": [(42, 74, False, False), (75, 83, False, True), (84, 89, False, False), (90, 182, False, False)]}
    out = {}
    for run, s in segs.items():
        out[run] = (EP / OLD[run][0], [(f, a, b) for lo, hi, a, b in s for f in range(lo, hi + 1)])
    return out


def json_labels():
    out = {}
    runs = {}
    for f, ep in LABELS:
        if f.exists():
            runs.update({k: dict(v, _dir=ep) for k, v in json.loads(f.read_text(encoding="utf-8"))["runs"].items()})
    for run, r in runs.items():
        if not isinstance(r.get("ranges"), list):      # unfinished / other format: skip
            continue
        fr = []
        for rg in r["ranges"]:
            lo, hi = rg["f"]
            for f in range(lo, hi + 1):
                fr.append((f, "A" in rg, "B" in rg))
        out[run] = (r["_dir"] / r["episode"], fr)
    return out


def can_labels():
    """{run: (can index, set of frames where the target can is visible)} for label files with can_visible.
    Target can = task // 2 from the episode name (live_fsm), red (0) for the scans, except the three
    can_<green|cyan|yellow>_pusher_centre scans: that can stands in the pusher (pos_note) and is visible throughout."""
    out = {}
    for f, _ in LABELS:
        if not f.exists():
            continue
        for run, r in json.loads(f.read_text(encoding="utf-8"))["runs"].items():
            if not isinstance(r.get("can_visible"), list):
                continue
            m = re.search(r"_task(\d+)_", r["episode"])
            idx = int(m.group(1)) // 2 if m else 0
            fr = set()
            for c in r["can_visible"]:
                lo, hi = c["f"] if isinstance(c, dict) else c
                fr.update(range(lo, hi + 1))
            col = re.search(r"can_(green|cyan|yellow)_pusher_centre", run)
            if col and not fr:      # pos_note: that colour stands in the pusher, visible in every frame (red is absent)
                idx, fr = {"green": 1, "cyan": 2, "yellow": 3}[col.group(1)], set(range(int(r["frames"])))
            out[run] = (idx, fr)
    return out


def score(reader, episode, frames):
    r = np.load(f"{episode}.npz")
    n = len(r["fovea_rgb"])
    res = []
    for f, a, b in frames:
        if f >= n:
            continue
        o = {"fovea_rgb": r["fovea_rgb"][f], "periph_rgb": r["periph_rgb"][f],
             "head_pan_deg": float(r["head_pan_deg"][f]), "head_tilt_deg": float(r["head_tilt_deg"][f]), "task_id": 0}
        _, vis = reader.percept(o)
        res.append((a, b, vis[4] > 0.5, vis[5] > 0.5))
    return np.array(res, bool).reshape(-1, 4)


def export(L, runs, path):
    out = {k: [] for k in ("fov", "per", "head", "A", "B", "run", "frame", "can_idx", "can_vis")}
    C = can_labels()
    for run in runs:
        episode, frames = L[run]
        r = np.load(f"{episode}.npz")
        n = len(r["fovea_rgb"])
        for f, a, b in frames:
            if f >= n:
                continue
            out["fov"].append(r["fovea_rgb"][f])
            out["per"].append(r["periph_rgb"][f])
            out["head"].append([float(r["head_pan_deg"][f]), float(r["head_tilt_deg"][f])])
            out["A"].append(a)
            out["B"].append(b)
            out["run"].append(str(run))
            out["frame"].append(f)
            out["can_idx"].append(C[run][0] if run in C else -1)
            out["can_vis"].append(run in C and f in C[run][1])
    D = {k: np.array(v) for k, v in out.items()}
    D["head"] = D["head"].astype(np.float32)
    np.savez_compressed(path, **D)
    print("exported", len(D["run"]), "frames of runs", sorted(set(D["run"].tolist())), "->", path)


def runkey(r):
    return (0, int(r), "") if r.isdigit() else (1, 0, r)


def fmt(x):
    a, b, pa, pb = x.T

    def rate(p, m):
        return f"{p[m].mean():.2f} ({m.sum():3d})" if m.any() else "  -       "
    return f"A recall {rate(pa, a)}  A false {rate(pa, ~a)}  B recall {rate(pb, b)}  B false {rate(pb, ~b)}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("encoders", nargs="+")
    ap.add_argument("--runs", nargs="*", default=None, help="only these runs (default: all labelled; 'scan' = all scan runs, 'fsm' = all live_fsm runs)")
    ap.add_argument("--json", default=None, help="append one row per encoder to this jsonl")
    ap.add_argument("--cans", action="store_true", help="score the target-can visibility (labels with can_visible)")
    ap.add_argument("--export", default=None, help="write all labelled frames (fov, per, head, A, B, run) to this npz "
                    "for hexa_percept --real (encoders are then ignored)")
    a = ap.parse_args()
    L = {**old_labels(), **json_labels()}
    runs = a.runs or sorted(L, key=runkey)
    if a.runs == ["scan"]:
        runs = sorted((r for r in L if not r.isdigit()), key=runkey)
    elif a.runs == ["fsm"]:
        runs = sorted((r for r in L if r.isdigit()), key=runkey)
    if a.cans:
        C = can_labels()
        for tag in a.encoders:
            rd = Reader(tag)
            print("== target can", tag)
            tot = []
            for run in runs:
                if run not in C:
                    continue
                idx, fr = C[run]
                episode, frames = L[run]
                r = np.load(f"{episode}.npz")
                x = []
                for f, _, _ in frames:
                    if f >= len(r["fovea_rgb"]):
                        continue
                    o = {"fovea_rgb": r["fovea_rgb"][f], "periph_rgb": r["periph_rgb"][f],
                         "head_pan_deg": float(r["head_pan_deg"][f]), "head_tilt_deg": float(r["head_tilt_deg"][f])}
                    x.append((f in fr, rd.percept(o)[1][idx] > 0.5))
                x = np.array(x, bool).reshape(-1, 2)
                tot.append(x)
                v, p = x.T
                print(f"  run {run:>30s} can {idx} recall {p[v].mean() if v.any() else float('nan'):.2f} ({v.sum():3d})"
                      f"  false {p[~v].mean() if (~v).any() else float('nan'):.2f} ({(~v).sum():3d})")
            x = np.concatenate(tot)
            v, p = x.T
            print(f"  total can recall {p[v].mean():.2f} ({v.sum()})  false {p[~v].mean():.2f} ({(~v).sum()})")
        return
    if a.export:
        export(L, runs, a.export)
        return
    for tag in a.encoders:
        rd = Reader(tag)
        print("==", tag)
        allx, row = [], {"kind": "hexa_real_goals", "encoder": tag, "runs": {}}
        for run in runs:
            x = score(rd, *L[run])
            allx.append(x)
            print(f"  run {run:>30s} n={len(x):3d}  {fmt(x)}")
            row["runs"][run] = x.sum(0).tolist() + [len(x)]
        x = np.concatenate(allx)
        print(f"  total  n={len(x):3d}  {fmt(x)}")
        a_, b_, pa, pb = x.T
        row["total"] = {"A_recall": float(pa[a_].mean()), "A_false": float(pa[~a_].mean()),
                        "B_recall": float(pb[b_].mean()), "B_false": float(pb[~b_].mean()), "n": int(len(x))}
        if a.json:
            with open(a.json, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
