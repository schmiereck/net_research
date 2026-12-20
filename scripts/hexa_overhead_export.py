"""Export live HexaPush frames with overhead-camera truth (ProveNet / antigravity overhead_v1, gt_* fields in the
episode npz, same keys as the simulation) as position + visibility labels for hexa_percept --overhead.

Per frame: robot pose from gt_robot_xy_yaw (only where gt_valid and |gt_dt_ms| <= --dt-max; the robot moves about
2 cm per 0.2 s step, so 150 ms costs ~1-2 cm), objects 0..5 (cans red, green, blue/cyan, yellow, goals A, B) in the
robot frame, visibility from the camera geometry as in the simulation (hexa_percept.in_view), and a mask m[6] which
objects carry a trusted label:
  - goals: always (fixed table positions);
  - cans: gt_cans_valid, but before the oracle fix (HexaPush 581ec8a, runs 43-49) only red was stable; green / blue
    of runs 48 / 49 come from the user's tape measurements, trusted until the robot centre first comes within 0.25 m
    of the can (afterwards the can may have been pushed);
  - a can the oracle places inside the robot body (< 0.09 m from the body centre) is masked: before HexaPush 7e3771e
    the blue board inside the robot was reported as the blue can.
--v2 adds the runs 51-60 and ProveNet's goal scans (data/episodes/live_scan/live_scan_live_goal*, robot standing at
0.35-1.05 m before a goal centre, head -22.5/0/+22.5 deg, lamp on / daylight) with a series field for the cross-check
by whole series: s1 = runs 43-50, s2 = 51-53, s3 = 54-57, s4 = 58-60, scan_on / scan_day = goal scans by light.

    python scripts/hexa_overhead_export.py --out <share>/hexapush/real_overhead_v1.npz
"""
import argparse
import glob
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netresearch.hexa_percept import CAM_X, HFOV, N_OBJ, in_view, share_dir, to_robot  # noqa: E402

EDGE_DEG = 6.0      # goals whose centre lies within +-6 deg of the side edge of the view: the goal box is wider than
                    # the 4 cm the visibility rule assumes, so the label "in view" is uncertain there (field edge)


def side_edge(rel, pan):
    dx, dy = rel[0] - CAM_X, rel[1]
    r = max(float(np.hypot(dx, dy)), 0.03)
    lim = HFOV / 2 + np.degrees(np.arctan2(0.04, r))
    return abs(abs(np.degrees(np.arctan2(dy, dx)) - pan) - lim) < EDGE_DEG

EP = Path(r"C:\Users\thomas\Projekte\HexaPush\data\episodes\live_fsm")
if not EP.exists():                 # worker PC without the HexaPush data: copy of the live_fsm episodes on the share
    EP = share_dir() / "live_fsm"
SCAN = Path(r"C:\Users\thomas\Projekte\HexaPush\data\episodes\live_scan")
# run number -> episode stamp (ProveNet ACC notes 2026-12-07)
RUNS = {"43": "1796634215", "44": "1796634343", "45": "1796634487", "46": "1796634623", "47": "1796634838",
        "48": "1796637113", "49": "1796637265", "50": "1796638327"}
RUNS_V2 = {**RUNS, "51": "1796658485", "52": "1796658692", "53": "1796658858", "54": "1796711353", "55": "1796712574",
           "56": "1796712677", "57": "1796712800", "58": "1796721685", "59": "1796721784", "60": "1796721901"}
SCAN_SKIP = ("goalB100_y+22_lamp_on_1", "goalB085_y+22_lamp_on_1")    # boxes / soldering station in view; _clean redone
# later series by ProveNet (ACC notes 2026-12-08), run id = episode stamp: s5 home-only walks (lamp), s6 task0
# (lamp), s7 task0 (diffused lamp), s8 task0 (bright), s9 task2 green as target (bright; leg servo failed during it),
# s10 task0 after the servo swap with the head left down at tilt -10 (can in the pusher, mostly unread by v8live)
LATER = {"s5": "1796734703 1796734803 1796734912 1796735028 1796735129 1796735224",
         "s6": "1796735641 1796735774 1796735876 1796735984 1796736094", "s7": "1796736969",
         "s8": "1796737361 1796737476 1796737599 1796737730", "s9": "1796739189 1796739338 1796739452",
         "s10": "1796746880",
         # s12 task0 with v10 (home walks), s13 task0 with v10 (pusher bit blind at the border, head down), s14 / s15
         # task0 with v12a (s14 head down, can in the pusher unread for 40 steps); s11 aborted, not used
         "s12": "1796755121 1796755268 1796755402", "s13": "1796755812 1796755934 1796756061",
         "s14": "1796803287", "s15": "1796811423",
         # s16 task0 with v12a (home walks), s18 one run per target colour (v12a + cip v13: red / yellow / green / blue),
         # s19 task0 x3 with the pixel colour gate, s20 = data block C: targets green (task2) / blue (task4) / yellow
         # (task6), 11 runs (2 with a head fault discarded by ProveNet)
         "s16": "1796818152 1796818316 1796818680", "s18": "1796836052 1796836179 1796836285 1796836402",
         "s19": "1796836961 1796837210 1796837458",
         "s20": "1796842812 1796843153 1796844787 1796845332 1796842943 1796844519 1796844918 1796842683 1796843037 "
                "1796844655 1796845195",
         # s21 = more of block C: targets yellow (task6) / blue (task4), 10 runs, 6 with the target in the pusher
         "s21": "1796846131 1796846417 1796846669 1796846935 1796847258 1796846262 1796846532 1796846802 1796847062 "
                "1796847370",
         # s22 target yellow x6 with safety_v2.5 (only 1796847848 with yellow in the pusher)
         "s22": "1796847585 1796847716 1796847848 1796847997 1796848137 1796848273",
         # d01-d04 live with v14 (+ cip v14): green / blue / yellow without gate (pixel v2.5; d04 v2.6 target colour),
         # red with gate 0.2
         "d01": "1796888329 1796888479", "d02": "1796889068 1796889216 1796889345 1796889477 1796889660 1796889842",
         "d03": "1796890151 1796890317 1796890489 1796890664 1796890793 1796891000 1796891132 1796891281",
         "d04": "1796898306 1796898452 1796898607 1796898747 1796898884 1796899021",
         # d05-d08 live with v14 + safety v2.8 (target colour), head down -9.93 again (Up_Down_Min 180), 10 runs each,
         # tasks 2 6 0 4 3 7 1 5 2 6; d07 with the target memory (ProveNet), d08 from 2026-12-11 11:47
         "d05": "1796931200 1796931333 1796931514 1796931649 1796931800 1796931941 1796932072 1796932230 1796932377 "
                "1796932639",
         "d06": "1796970837 1796970971 1796971106 1796971368 1796971543 1796971676 1796971806 1796971935 1796972075 "
                "1796972205",
         "d07": "1796977170 1796977357 1796977498 1796977637 1796979471 1796979644 1796979800 1796979935 1796980680 "
                "1796980873",
         "d08": "1796986055 1796986287 1796986501 1796986696 1796986897 1796987298 1796987519 1796987720 1796987917 "
                "1796988048",
         # d09 (2026-12-11 evening) / d10 (2026-12-12 morning): v16 encoders live, new overhead calibration (camera
         # ~5 cm higher, k1 -0.445); d10 = test series, never trained on
         "d09": "1797010130 1797010317 1797010450 1797011751 1797011974 1797012171 1797012305 1797012570",
         "d10": "1797056713 1797056897 1797057078 1797057268 1797057468 1797057675 1797057890 1797058078",
         # 2026-12-12 live (ProveNet): d13 / d14 v17a with sun on the table, without --pixel-target-color; d15 v17a, lamp
         # partly taped (since d12-S2), set-up mirrored (green / yellow on +y); d16 / d17 v16a, same light; d18 v16a, lamp
         # fully bright (washed-out table); d19 v16a, d10 set-up, lamp adjusted = test series, never trained on
         "d13": "1797081252", "d14": "1797085529 1797085718 1797085912 1797086841 1797087015 1797087189",
         "d15": "1797094773 1797094972 1797095108 1797095345 1797095523 1797095668 1797095838 1797096103",
         "d16": "1797097243", "d17": "1797097790 1797097994", "d18": "1797099778 1797099974 1797100115",
         "d19": "1797101636 1797101821 1797102020 1797102194 1797102382 1797102538 1797102746 1797102926",
         # d20 / d21 v16a with ProveNet's can guard (d20: fsm_proposed_action logged after the guard), light as d19;
         # test series, never trained on
         "d20": "1797105151 1797105349 1797105548 1797105740 1797105903 1797106099 1797106334 1797106596",
         "d21": "1797107973 1797108175 1797108371 1797108551 1797108722 1797108918 1797109083 1797109257",
         # 2026-12-13 live (ProveNet), v16a: e01 single runs before the blocks; f01-f09 = blocks of 4 runs R/G/B/Y with
         # the cans placed freely by the user once per block (from f04 also near the long walls and the goals), home
         # way from f02 on steered by the overhead camera (--home-overhead), pusher head v16acy from 1797192565 on
         "e01": "1797152901 1797179832 1797185918 1797186139 1797186383 1797186578 1797186775 1797186913 1797187101",
         "f01": "1797189808 1797189870 1797189916 1797190015", "f02": "1797190337 1797190386 1797190446 1797191009",
         "f03": "1797191514 1797191562 1797191649 1797191705", "f04": "1797192401 1797192458 1797192522 1797192565",
         "f05": "1797192810 1797192856 1797192930 1797192991", "f06": "1797193532 1797193615 1797193669 1797193735",
         "f07": "1797194930 1797194980 1797195104 1797195152", "f08": "1797195414 1797195463 1797195517 1797195578",
         "f09": "1797195755 1797195815 1797195951 1797195995",
         # 2026-12-14 latin square (ProveNet, user OK): 4 set-ups x R/G/B/Y, each colour once at goal-A end (-0.60,+0.10),
         # goal-B end (+0.60,-0.10), side (+0.25,+0.28), side (-0.25,-0.28); v16a + pusher head v16acz
         "q01": "1797228287 1797228345 1797228418 1797228465", "q02": "1797230255 1797230331 1797230396 1797230445",
         "q03": "1797230783 1797230866 1797230922 1797230995", "q04": "1797231612 1797231672 1797231785 1797231854",
         # 2026-12-14 free set-ups h1-h9 (ProveNet, user OK): v17h + pusher head v16acz, gate 0.1 for green + yellow,
         # pixel-strong 8, from h7 on head vote only with pixel bit; h3/h4/h5/h7/h8 yellow at the goal-A end
         "h01": "1797243467 1797243551", "h02": "1797243972 1797244042 1797244109 1797244180",
         "h03": "1797247159 1797247226 1797247298 1797247337", "h04": "1797247565 1797247610 1797247658 1797247718",
         "h05": "1797247916 1797247970 1797248064 1797248143", "h06": "1797249864 1797249917",
         "h07": "1797250238 1797250294 1797250363 1797250418", "h08": "1797251894 1797251974 1797252039 1797252110",
         "h09": "1797252562 1797252618 1797252683 1797252751",
         # 2026-12-14 afternoon (ProveNet): v17h + pusher head of v17h; ab1-ab3 A/B series, k01-k04 = ProveNet's free series
         # f1-f4 (renamed: f01-f09 exist), ta01 = all four cans at the goal-A end (x -0.59..-0.66)
         "ab01": "1797266045 1797266102 1797266188 1797266247", "ab02": "1797270127 1797270185 1797270250 1797270307",
         "ab03": "1797273401 1797273473 1797273539 1797273600", "k01": "1797274001 1797274051 1797274110 1797274167",
         "k02": "1797279081 1797279133 1797279205 1797279277", "k03": "1797279855 1797279929 1797279989 1797280037",
         "k04": "1797280557 1797280629 1797280696 1797280743", "ta01": "1797282460 1797282534 1797282619 1797282694",
         # 2026-12-15 (ProveNet): yellow at the goal-A end with a light wooden cabinet behind goal A (yellow false alarm);
         # j01 v17j, n01 v17n, o01 v17o (same layout), c01 v17n with the cabinet covered
         "j01": "1797331984 1797332043 1797332119 1797332192", "n01": "1797341818 1797341890 1797341961 1797342072",
         "o01": "1797342799 1797342868 1797342939 1797343013", "c01": "1797344240",
         # 2026-12-15 evening (ProveNet): v17q live; vq01 = ProveNet's q1 (q01 exists), vq02 yellow 7 cm before the +y wall
         "vq01": "1797352840 1797352896 1797352959 1797353028", "vq02": "1797353235 1797353309 1797353363 1797353435",
         # 2026-12-15 night (ProveNet): vq03-vq05 v17q (vq05 with --capture-creep 4), vs01-vs04 v17s + creep, own set-up each
         "vq03": "1797356350 1797356407 1797356460 1797356522", "vq04": "1797356763 1797356822 1797356885 1797356955",
         "vq05": "1797362460 1797362540 1797362603 1797362677", "vs01": "1797366948 1797367011 1797367078 1797367146",
         "vs02": "1797367326 1797367387 1797367440 1797367494", "vs03": "1797367673 1797367742 1797367821 1797367876",
         "vs04": "1797368487 1797368524 1797368584 1797368656",
         # 2026-12-16 (ProveNet): v17s + cip v17s; vc01 = ProveNet's vc1, vc02 the next series (no name given);
         # vh01-vh09 with --capture-head-votes 2; vh08/vh09 yellow false alarm on the table corner at about (-0.7, +0.3)
         "vc01": "1797404307 1797404387 1797404456 1797404508", "vc02": "1797408340 1797408414 1797408479 1797408543",
         "vh01": "1797413083 1797413157 1797413223 1797413283", "vh02": "1797413672 1797413801 1797413868 1797413917",
         "vh03": "1797414701 1797414751 1797414811 1797414870", "vh04": "1797416231 1797416272 1797416336 1797416420",
         "vh05": "1797420623 1797420671 1797420718 1797420779", "vh06": "1797421114 1797421157 1797421216 1797421267",
         "vh07": "1797422557 1797422610 1797422666 1797422731", "vh08": "1797424340 1797424408 1797424468 1797424516",
         "vh09": "1797431705 1797431777 1797431831 1797431895",
         # after real_overhead_v20 (test only for v17t/u): vh10 yellow cip false capture beside the pusher; vh11 = next series (name not given)
         "vh10": "1797434816 1797434883 1797434920 1797434974", "vh11": "1797435930 1797435999 1797436061 1797436122",
         # 2026-12-16 evening (ProveNet): vh12-vh14 v17s, vt01-vt04 v17t (vt02 task6 drove at the table corner, steps 17-31)
         "vh12": "1797438688 1797438746 1797438807 1797438854", "vh13": "1797440586 1797440658 1797440730 1797440776",
         "vh14": "1797447713 1797447798 1797447853 1797447919", "vt01": "1797448732 1797448779 1797448848 1797448907",
         "vt02": "1797449579 1797449655 1797449713 1797449792", "vt03": "1797450617 1797450691 1797450756 1797450825",
         "vt04": "1797450998 1797451077 1797451140 1797451189"}
# ProveNet's approach runs (robot/live_approach.py, 2026-12-12): start pose by the overhead camera, walk at a goal (d11)
# or a can (d12) and back, head 0 / -9.93 alternating every 3 cycles. Cans known to be OFF the table are labelled
# "not in view" (trusted negative, no position loss): d11 no cans at all, d12 red and blue removed.
APPROACH = Path(r"C:\Users\thomas\Projekte\HexaPush\data\episodes\live_approach")
ABSENT = {"d11": (0, 1, 2, 3), "d12": (0, 2)}
SERIES_OF = {st: se for se, sts in LATER.items() for st in sts.split()}
STABLE_FROM = 50                       # oracle fix 581ec8a: all four cans trusted from this run on
TAPE = {"48": {1: (0.43, 0.26)}, "49": {2: (0.37, -0.35)}}
# standing scans by ProveNet 2026-12-10 (live_scan_dry_*): gy = green + yellow side by side (search confusion), cp = one
# can in / half in / before the pusher (pusher head); overhead truth lost in the lamp hotspot -> those cans untrusted
# Pi server with Up_Down_Min 165 from 2026-12-10 18:30 (RaspClaws cc1931d): "look down" is really -14.89 deg, logged as
# the commanded -9.93; affects the cp_h scans (frames 6-11) and every later run (ProveNet, ACC 2026-12-10)
TILT_FIX = {f"scan_cp:cp_h{i:02d}": -14.89 for i in range(1, 10)}
# overhead oracle artefacts in live runs: can k untrusted from frame f on (ProveNet 2026-12-16: vt04 task2, yellow put on green's place)
GT_BAD_FROM = {"1797451140": {3: 16}}
DRY_BAD = {"scan_cp:cp_y01": (0, 1, 2, 3), "scan_gy:gy02": (3,), "scan_cp:cp_h06": (3,)}


def series_of(run):
    if ":" in run:
        return run.split(":")[0]
    if run in SERIES_OF:
        return SERIES_OF[run]
    r = int(run)
    return "s1" if r <= 50 else "s2" if r <= 53 else "s3" if r <= 57 else "s4"


def export_run(run, stamp, dt_max, f=None):
    f = f or glob.glob(str(EP / f"live_fsm_*_{stamp}.npz"))[0]
    d = np.load(f)
    T = len(d["action_id"])
    pose, ok = d["gt_robot_xy_yaw"], d["gt_valid"] & (np.abs(d["gt_dt_ms"]) <= dt_max)
    tilt = d["head_tilt_deg"].astype(np.float32).copy()
    if run in TILT_FIX:
        tilt[tilt < -5] = TILT_FIX[run]
    cans = d["gt_cans_xy"].copy()
    cm = d["gt_cans_valid"].copy()
    if ":" not in run and run not in SERIES_OF and int(run) < STABLE_FROM:
        cm[:, 1:] = False
    for k in DRY_BAD.get(run, ()):
        cm[:, k] = False
    for k, f0 in GT_BAD_FROM.get(run.split(":")[-1], {}).items():
        cm[f0:, k] = False
    for k, xy in TAPE.get(run, {}).items():
        near = np.linalg.norm(pose[:, :2] - np.array(xy), axis=-1) < 0.25
        first = np.flatnonzero(near & d["gt_valid"])
        until = first[0] if len(first) else T
        cans[:, k] = xy
        cm[:, k] = np.arange(T) < until
    pos = np.zeros((T, N_OBJ, 2), np.float32)
    vis = np.zeros((T, N_OBJ), bool)
    m = np.zeros((T, N_OBJ), bool)
    edge = np.zeros((T, N_OBJ), bool)
    for t in range(T):
        if not ok[t]:
            continue
        pos[t, :4] = to_robot(cans[t], pose[t])
        pos[t, 4:] = to_robot(d["gt_goals_xy"], pose[t])
        for k in range(N_OBJ):
            z0, z1 = (0.0, 0.11) if k < 4 else (0.0, 0.15)
            vis[t, k] = in_view(pos[t, k], float(d["head_pan_deg"][t]), float(tilt[t]), z0, z1)
            edge[t, k] = k >= 4 and side_edge(pos[t, k], float(d["head_pan_deg"][t]))
        inside = np.linalg.norm(np.nan_to_num(pos[t, :4], nan=9.0), axis=-1) < 0.09
        m[t, :4], m[t, 4:] = cm[t] & np.isfinite(pos[t, :4]).all(-1) & ~inside, True
    pm = m.copy()                           # position label trusted (m: visibility label trusted)
    for k in ABSENT.get(series_of(run), ()):
        pos[:, k], vis[:, k], m[:, k], pm[:, k] = 0.0, False, ok, False
    pos = np.nan_to_num(pos)                # invalid cans are NaN in the oracle data; masked, but NaN x 0 = NaN
    keep = ok
    task = int(re.search(r"_task(\d+)_", f).group(1)) if "_task" in f else -1
    return {"fov": d["fovea_rgb"][keep], "per": d["periph_rgb"][keep],
            "head": np.stack([d["head_pan_deg"], tilt], -1).astype(np.float32)[keep],
            "pos": pos[keep], "vis": vis[keep], "m": m[keep], "pm": pm[keep], "run": np.full(keep.sum(), run),
            "frame": np.flatnonzero(keep), "task": np.full(keep.sum(), task),
            "series": np.full(keep.sum(), series_of(run)), "edge": edge[keep],
            # can k in the pusher (overhead oracle, geometric funnel flag) and whether that label is trusted
            "cip": (d["gt_can_in_pusher"].astype(bool) & cm)[keep] if "gt_can_in_pusher" in d.files else np.zeros((keep.sum(), 4), bool),
            "cip_m": cm[keep] if "gt_can_in_pusher" in d.files else np.zeros((keep.sum(), 4), bool),
            "safety": (d["safety_bits"] if "safety_bits" in d.files else np.zeros(T, np.int64))[keep].astype(np.int64),
            # absolute state for the sim twins (scripts/hexa_sim_twin.py): robot pose, cans (NaN = unknown), whether the
            # robot moved into this frame (camera blur in the sim depends on it), head angles as commanded
            "robot_abs": pose[keep].astype(np.float32), "cans_abs": np.where(cm[:, :, None], cans, np.nan)[keep].astype(np.float32),
            "moved": np.r_[False, (d["action_id"][:-1] >= 1) & (d["action_id"][:-1] <= 8)][keep] if "action_id" in d.files else np.zeros(keep.sum(), bool),
            "phase": (d["phase"] if "phase" in d.files else np.full(T, ""))[keep].astype("<U8")}


def scan_runs():
    out = {}
    for f in sorted(glob.glob(str(SCAN / "live_scan_live_goal*.npz"))):
        name = Path(f).name[len("live_scan_live_"):-4]
        if name.startswith(SCAN_SKIP):
            continue
        light = "scan_day" if "lamp_off_daylight" in name else "scan_on"
        out[f"{light}:{name.split('_lamp')[0]}"] = f
    return out


def approach_runs():
    out = {}
    for f in sorted(glob.glob(str(APPROACH / "live_approach_d*.npz"))):
        d = np.load(f)
        out[f"{d['series']}:{d['run_id']}"] = f
    return out


def dry_runs():
    out = {}
    for f in sorted(glob.glob(str(SCAN / "live_scan_dry_*_lamp_on_*.npz"))):
        tag = Path(f).name[len("live_scan_dry_"):].split("_lamp")[0]
        out[f"scan_{tag[:2]}:{tag}"] = f
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(share_dir() / "real_overhead_v1.npz"))
    ap.add_argument("--dt-max", type=float, default=150.0)
    ap.add_argument("--runs", nargs="*", default=None, help="run=stamp pairs instead of the built-in runs 43-50")
    ap.add_argument("--v2", action="store_true", help="runs 43-60 plus the goal scans, with series labels")
    ap.add_argument("--later", action="store_true", help="with --v2: also the later series s5-s10")
    ap.add_argument("--dry", action="store_true", help="with --v2: also the standing scans gy / cp (2026-12-10)")
    ap.add_argument("--approach", action="store_true", help="with --v2: also ProveNet's approach runs d11+ (2026-12-12)")
    a = ap.parse_args()
    runs = dict(x.split("=") for x in a.runs) if a.runs else RUNS_V2 if a.v2 else RUNS
    parts = [export_run(r, s, a.dt_max) for r, s in runs.items()]
    if a.v2:
        parts += [export_run(r, None, a.dt_max, f) for r, f in scan_runs().items()]
    if a.later:
        parts += [export_run(st, st, a.dt_max) for st in SERIES_OF]
    if a.dry:
        parts += [export_run(r, None, a.dt_max, f) for r, f in dry_runs().items()]
    if a.approach:
        parts += [export_run(r, None, a.dt_max, f) for r, f in approach_runs().items()]
    D = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    np.savez_compressed(a.out, **D)
    for p in parts:
        print(f"run {p['run'][0]} task {p['task'][0]} frames {len(p['run'])}  label share per object {p['m'].mean(0).round(2)}"
              f"  in view (labelled) {[int((p['vis'][:, k] & p['m'][:, k]).sum()) for k in range(N_OBJ)]}")
    print("total", len(D["run"]), "->", a.out)


if __name__ == "__main__":
    main()
