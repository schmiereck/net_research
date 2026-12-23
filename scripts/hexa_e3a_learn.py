"""N2 (HexaPush SPEC 0.3 section 7.2/7.5): learned E3a space memory vs the explicit reference E3aB1.

Task-free recurrent filter, trained on real live_fsm episodes with overhead truth (episodes that start at home), held
out vh12-vh14 + vt01-vt04 (the 28 test episodes of the B1 study), validation vh05 + vh06 + vc02 (model selection).

Input per step (no gt): encoder outputs of v17t (per object: seen = vis > 0.5 and |pan| < 7.5 deg, range, bearing
cos/sin, vis prob), previous executed action one-hot + gait cycles, head pan/tilt, start yaw (cos/sin, given by the
caller like E3aB1's yaw0). Variants:
  G1  GRU on these inputs
  G2  G1 + the frozen 128-d encoder latent
  H1  G1 + the E3aB1 state of the same step (pose, cov, can map) -> learns a correction of B1
Output: pose (x, y, yaw) + diagonal log-variance, 4 cans in world frame + diagonal log-variance (Gaussian NLL).
A can counts as known once the encoder has seen it (same rule as E3aB1), age = steps since last sighting.
Augmentation (training only): world rotated by 180 deg (goal identities swapped, start yaw pi; exact physics, not for
G2 whose latent carries the goal identity), input noise (bearing 3 deg, range 5 %, 5 % dropped sightings).

  python scripts/hexa_e3a_learn.py --kinds G1 G2 H1 --seeds 0 1 [--test] [--out results/hexa_e3a_learn.jsonl]
"""
import argparse, json, math, sys, time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import hexa_overhead_export as ex  # noqa: E402
from hexa_e3a_bench import cache, epfile, metrics  # noqa: E402
from netresearch.hexa_e3a import E3aB1, E3aH1, MOTION_B1, h1_features, make_net, meas, wrap  # noqa: E402

TEST = "vh12 vh13 vh14 vt01 vt02 vt03 vt04".split()
VAL = "vh05 vh06 vc02".split()
BAD = {"1797451140": {3: 16}}
PAN_MAX = 7.5
SWAP = [0, 1, 2, 3, 5, 4]


def base_yaw0(e):
    """SPEC convention: start facing +x (yaw0 0) for target goal A (even task), pi for goal B (odd task)."""
    return math.pi if int(e["task_id"][0]) % 2 else 0.0


def home_start(e):
    ok = e["gt_valid"]
    if not ok.any():
        return False
    i = int(np.argmax(ok))
    g = e["gt_robot_xy_yaw"][i]
    return i <= 3 and math.hypot(g[0], g[1]) < 0.10 and abs(math.degrees(wrap(g[2] - base_yaw0(e)))) < 25


from netresearch.hexa_percept import share_dir  # noqa: E402
SHARE = share_dir()                         # <OneDrive>/.../NetResearch/data/hexapush on this PC or the worker
SIM_VAL_SEEDS = (113, 114, 115)
LIVE_TEST = ("vh1", "vp1", "vo1")          # live planner-stack series held out (vo1: obstacle by hand, own row)
LIVE_NEW = ("vh2", "vf1")                  # exported 2026-12-18 (vf1 with the new RaspClaws straight-walk calibration): held out
PUSH_VAL_SEEDS = (208, 209)
VG1 = ["1797625195", "1797625360", "1797625491", "1797625648"]
LEGACY_TRAIN = ("vs1", "vs2", "vs3")       # live train series of H2 / H3 (manifest grew later)
# --live2 (2026-12-19): RaspClaws straight-walk calibration from vf1 on (FORWARD yaw -2.5 deg -> 0 per step)
LIVE2_TRAIN = ("vs1", "vs2", "vs3", "vh2", "vf1", "vg1", "vg2")
LIVE2_TEST = ("vg3", "vc1")                 # live push series held out
LIVE_AB = ("va1", "vb1", "vb2")             # live A/B H2-s0 vs H4a-s1 (2026-12-19), held out, own row with --live2
LIVE_LOOK = ("vh6", "vh7")                 # live runs with head looks (vh6 H6all-s0, vh7 H7all-s0, 2026-12-20); train only with --live-all
POST_CAL = ("vf1", "vg1", "vg2", "vg3", "vc1", "va1", "vb1", "vb2", "vh6", "vh7")
POST_CAL_TRAIN = ("vf1", "vg1", "vg2")


def live_series():
    """stamp -> series of the live planner-stack episodes on the share."""
    m = json.load(open(SHARE / "e3a_stack_live" / "manifest.json"))
    return {ep["stamp"]: ep["series"] for ep in m["episodes"]}


def stamp_of(st):
    return Path(str(st)).stem.split("_")[-1]


def post_cal(st):
    return live_series().get(stamp_of(st)) in POST_CAL


def calibrate_post_cal():
    """Median ego-motion per action (overhead truth, amount_cycles 1) of the post-calibration TRAIN series."""
    R = {}
    for stamp, se in live_series().items():
        if se not in POST_CAL_TRAIN:
            continue
        d = np.load(next((SHARE / "e3a_stack_live").glob(f"live_fsm_*_{stamp}.npz")))
        g, v = d["gt_robot_xy_yaw"], d["gt_valid"] & (np.abs(d["gt_dt_ms"]) <= 60)
        for t in range(len(g) - 1):
            if v[t] and v[t + 1] and float(d["amount_cycles"][t]) == 1.0:
                c, s_ = math.cos(g[t, 2]), math.sin(g[t, 2])
                dx = g[t + 1, :2] - g[t, :2]
                R.setdefault(int(d["action_id"][t]), []).append(
                    (c * dx[0] + s_ * dx[1], -s_ * dx[0] + c * dx[1], math.degrees(wrap(g[t + 1, 2] - g[t, 2]))))
    out = dict(MOTION_B1)
    for a_ in range(1, 9):
        if len(R.get(a_, [])) >= 30:
            out[a_] = tuple(round(float(x), 4) for x in np.median(np.array(R[a_]), 0))
    return out


MOTION_ERA = {"on": False, "v2": None}      # --motion2: E3aB1 input uses the post-calibration table for those episodes


def motion_for(st):
    if MOTION_ERA["on"] and post_cal(st):
        return MOTION_ERA["v2"]
    return MOTION_B1


def stack_episodes(push=False, live2=False, headlook=False, live_all=False):
    """Planner-stack episodes (HexaPush tools/export_e3a_stack_episodes.py): sim_s1_v7 full_trip (train seeds 101-112,
    val 113-115) and live --home-stack (vs1-vs3 home starts for training; vh1, vp1, vo1 held out)."""
    sim = json.load(open(SHARE / "e3a_stack_sim_v7" / "manifest.json"))
    tr, va, te, vo = [], [], [], []
    for f in sorted((SHARE / "e3a_stack_sim_v7").glob("*.npz")):
        seed = int(np.load(f)["scene_seed"])
        (va if seed in SIM_VAL_SEEDS else tr).append(str(f))
    if push:                               # push_goal / collect_center / push_corners, seeds 201-207 train, 208-209 val
        for f in sorted((SHARE / "e3a_stack_sim_v7_push").glob("*.npz")):
            seed = int(np.load(f)["scene_seed"])
            (va if seed in PUSH_VAL_SEEDS else tr).append(str(f))
    if headlook:                           # HexaPush 73f81d7: push_cross, v18c-s1 head looks, contact slip; 306 val
        for f in sorted((SHARE / "e3a_stack_sim_v7_headlook").glob("*.npz")):
            (va if int(np.load(f)["scene_seed"]) == 306 else tr).append(str(f))
    tn, ab = [], []
    live = json.load(open(SHARE / "e3a_stack_live" / "manifest.json"))
    for ep in live["episodes"]:
        if ep["series"] in HOLD_OUT:
            continue
        f = str(next((SHARE / "e3a_stack_live").glob(f"live_fsm_*_{ep['stamp']}.npz")))
        if live2:
            if ep["series"] == "vo1":
                vo.append(f)
            elif live_all and ep["series"] in LIVE_AB + LIVE2_TEST + LIVE_LOOK:
                if home_start(np.load(f)):
                    tr.append(f)
            elif ep["series"] in LIVE_AB:
                ab.append(f)
            elif ep["series"] in LIVE2_TEST:
                tn.append(f)
            elif ep["series"] in LIVE_TEST:
                te.append(f)
            elif ep["series"] in LIVE2_TRAIN and home_start(np.load(f)):
                tr.append(f)
            continue
        if ep["series"] == "vo1":
            vo.append(f)
        elif ep["series"] in LIVE_NEW:
            tn.append(f)
        elif ep["series"] in LIVE_TEST:
            te.append(f)
        elif ep["series"] in LEGACY_TRAIN and home_start(np.load(f)):
            tr.append(f)
    stack_episodes.live_new = tn
    stack_episodes.live_ab = ab
    return tr, va, te, vo, sim.get("count")


def episodes():
    tr, va, te = [], [], []
    for se, sts in ex.LATER.items():
        for st in sts.split():
            fs = list(ex.EP.glob(f"live_fsm_*_{st}.npz"))
            if not fs:
                continue
            e = np.load(fs[0])
            if se in TEST:
                te.append(st)
            elif home_start(e):
                (va if se in VAL else tr).append(st)
    return tr, va, te


WALK = (1, 2, 5, 6)                         # FORWARD, BACKWARD, ARC_LEFT, ARC_RIGHT
TURNS = (3, 4, 7, 8)
HOLD_OUT = ()                               # --hold-out: live series left out of every split
STALL_KEEP = 1.0                            # --stall-keep: share of stalled walk steps kept in training sequences
# --goal-drop (2026-12-23, HighLevel / turn diagnosis): share of training copies with 1-2 windows in which every goal
# sighting is removed (vis 0, so the GRU input and the inner E3aB1 both see no goal); windows of DROP_LEN steps, each
# placed over a turn with probability DROP_TURN (otherwise anywhere). 0 = off (no extra random draws: as before).
GOAL_DROP, DROP_LEN, DROP_TURN = 0.0, (20, 60), 0.8
DROP_STATS = {"copies": 0, "drop_copies": 0, "frames": 0, "masked": 0, "turns": 0, "turns_masked": 0,
              "turns_in_drop_copies": 0}


def drop_windows(acts, rng, p_turn=None, n_len=None):
    """[T] bool: 1-2 goal-free windows; with probability p_turn a window starts 0..len/2 steps before a random turn."""
    p_turn = DROP_TURN if p_turn is None else p_turn
    lo, hi = DROP_LEN if n_len is None else n_len
    T = len(acts)
    m = np.zeros(T, bool)
    turns = [t for t in range(T) if int(acts[t]) in TURNS]
    for _ in range(int(rng.integers(1, 3))):
        n = int(rng.integers(lo, hi + 1))
        if turns and rng.random() < p_turn:
            s0 = turns[int(rng.integers(len(turns)))] - int(rng.integers(0, n // 2 + 1))
        else:
            s0 = int(rng.integers(0, max(T - n, 1)))
        m[max(s0, 0):max(s0, 0) + n] = True
    return m


def stall_steps(e):
    """t where a walk action advanced the robot < 0.5 cm in its commanded direction by the overhead truth (stuck at a
    can / the rail, or sliding sideways)."""
    g, v, a = e["gt_robot_xy_yaw"], e["gt_valid"], e["action_id"]
    out = []
    for t in range(len(a) - 1):
        if v[t] and v[t + 1] and int(a[t]) in WALK:
            d = g[t + 1, :2] - g[t, :2]
            fwd = math.cos(g[t, 2]) * d[0] + math.sin(g[t, 2]) * d[1]
            if (-fwd if int(a[t]) == 2 else fwd) < 0.005:
                out.append(t)
    return out


def build(st, enc, rot=False, rng=None):
    """One episode -> dict of arrays: x [T,F] (G1 features), lat [T,128], b1 [T,27], targets and masks.
    Training copies (rng given) drop each stalled walk step with probability 1 - STALL_KEEP: the frame after a stall
    looks like the frame before it, so the sequence stays consistent with one action less."""
    e = np.load(epfile(st))
    o = cache(enc, st)
    T = len(e["action_id"])
    yaw0 = float(wrap(base_yaw0(e) + (math.pi if rot else 0.0)))
    cm_full = e["gt_cans_valid"].copy()
    for k, f0 in BAD.get(st, {}).items():
        cm_full[f0:, k] = False
    if rng is not None and STALL_KEEP < 1.0:
        drop = {t for t in stall_steps(e) if rng.random() > STALL_KEEP}
        if drop:
            ix = np.array([t for t in range(T) if t not in drop])
            sub = lambda x: x[ix] if getattr(x, "ndim", 0) and len(x) == T else x
            e = {k: sub(e[k]) for k in e.files}
            o = {k: sub(v) for k, v in o.items()}
            cm_full = cm_full[ix]
            T = len(ix)
    pan = e["head_pan_deg"].astype(np.float32)
    tilt = e["head_tilt_deg"].astype(np.float32)
    acts = e["action_id"].astype(int)
    gdrop = np.zeros(T, bool)
    if rng is not None and GOAL_DROP > 0:
        if rng.random() < GOAL_DROP:
            gdrop = drop_windows(acts, rng)
            DROP_STATS["drop_copies"] += 1
            DROP_STATS["turns_in_drop_copies"] += int(np.isin(acts, TURNS).sum())
        DROP_STATS["copies"] += 1
        DROP_STATS["frames"] += T
        DROP_STATS["masked"] += int(gdrop.sum())
        DROP_STATS["turns"] += int(np.isin(acts, TURNS).sum())
        DROP_STATS["turns_masked"] += int((gdrop & np.isin(acts, TURNS)).sum())
    cyc = e["amount_cycles"].astype(np.float32) if "amount_cycles" in e else np.ones(T, np.float32)
    f = E3aB1(start="home", yaw0=yaw0, pan_max=PAN_MAX, motion=motion_for(st))
    X, B, SEEN = [], [], []
    for t in range(T):
        r, b = meas(o["pos"][t], o["dist"][t])
        vp = o["vis"][t].astype(np.float64)
        seen = (vp > 0.5) & (abs(pan[t]) < PAN_MAX)
        if rng is not None:
            b = b + rng.normal(0, math.radians(3.0), 6)
            r = r * np.exp(rng.normal(0, 0.05, 6))
            seen = seen & (rng.random(6) > 0.05)
        if gdrop[t]:                         # goal-free window: no goal for the GRU input nor the inner E3aB1
            seen[4:6] = False
            vp[4:6] = 0.0
        if rot:
            r, b, vp, seen = r[SWAP], b[SWAP], vp[SWAP], seen[SWAP]
        a = acts[t - 1] if t > 0 else 13
        c = cyc[t - 1] if t > 0 else 0.0
        SEEN.append(seen[:4].copy())
        # E3aB1 on exactly these (noisy, possibly rotated) observations
        pos = np.stack([r * np.cos(b), r * np.sin(b)], -1)
        stt = f.step({"pos": pos, "vis_prob": np.where(seen, 0.9, 0.1), "dist_cls": r, "prev_action_id": int(a),
                      "prev_amount_cycles": float(c), "head_pan_deg": 0.0})
        g1, bf = h1_features(r, b, vp, seen, a, c, pan[t], tilt[t], yaw0, stt)
        X.append(g1); B.append(bf)
    SEEN = np.array(SEEN)
    known = np.maximum.accumulate(SEEN, 0)
    age = np.full((T, 4), -1)
    for k in range(4):
        last = -1
        for t in range(T):
            if SEEN[t, k]:
                last = t
            age[t, k] = t - last if last >= 0 else -1
    g = e["gt_robot_xy_yaw"].astype(np.float32).copy()
    cans = e["gt_cans_xy"].astype(np.float32).copy()
    if rot:
        g[:, :2] *= -1; g[:, 2] = wrap(g[:, 2] + np.pi); cans *= -1
    okp = e["gt_valid"] & (np.abs(e["gt_dt_ms"]) <= 60.0)
    cm = cm_full
    return {"x": np.array(X), "lat": o["latent"].astype(np.float32), "b1": np.array(B), "g": g, "cans": cans,
            "okp": okp, "cm": cm & known & okp[:, None], "known": known, "age": age, "st": st, "rot": rot}


def Net(nin):
    return make_net(nin)


def feats(d, kind):
    x = d["x"]
    if kind == "G2":
        x = np.c_[x, d["lat"]]
    if kind == "H1":
        x = np.c_[x, d["b1"]]
    return x


def batch(ds, kind):
    T = max(len(d["x"]) for d in ds)
    n = len(ds)
    F = feats(ds[0], kind).shape[1]
    X = np.zeros((n, T, F), np.float32); G = np.zeros((n, T, 3), np.float32); C = np.zeros((n, T, 4, 2), np.float32)
    MP = np.zeros((n, T), np.float32); MC = np.zeros((n, T, 4), np.float32)
    for i, d in enumerate(ds):
        L = len(d["x"])
        X[i, :L] = np.nan_to_num(feats(d, kind)); G[i, :L] = np.nan_to_num(d["g"]); C[i, :L] = np.nan_to_num(d["cans"])
        MP[i, :L] = d["okp"]; MC[i, :L] = d["cm"]
    return [torch.from_numpy(a) for a in (X, G, C, MP, MC)]


def nll(out, G, C, MP, MC):
    e_xy = out["xy"] - G[..., :2]
    yaw = torch.atan2(out["cs"][..., 1], out["cs"][..., 0])
    e_y = torch.remainder(yaw - G[..., 2] + math.pi, 2 * math.pi) - math.pi
    e = torch.cat([e_xy, e_y[..., None]], -1)
    lp = (0.5 * (e ** 2 / out["lvp"].exp() + out["lvp"])).sum(-1)
    lp = (lp * MP).sum() / MP.sum().clamp(min=1)
    ec = out["cans"] - C
    lc = (0.5 * (ec ** 2 / out["lvc"].exp() + out["lvc"])).sum(-1)
    lc = (lc * MC).sum() / MC.sum().clamp(min=1)
    norm = (out["cs"].norm(dim=-1) - 1).pow(2).mean()
    return lp + lc + 0.1 * norm


def train(kind, seed, tr, va, epochs, log):
    torch.manual_seed(seed); np.random.seed(seed)
    net = Net(feats(tr[0], kind).shape[1])
    opt = torch.optim.Adam(net.parameters(), lr=2e-3, weight_decay=1e-5)
    Vb = batch(va, kind)
    best, best_state = 1e9, None
    for ep in range(epochs):
        net.train()
        idx = np.random.permutation(len(tr))
        for j in range(0, len(idx), 16):
            X, G, C, MP, MC = batch([tr[i] for i in idx[j:j + 16]], kind)
            loss = nll(net(X), G, C, MP, MC)
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step()
        net.eval()
        with torch.no_grad():
            v = float(nll(net(Vb[0]), *Vb[1:]))
        if v < best:
            best, best_state = v, {k: t.clone() for k, t in net.state_dict().items()}
        if ep % 10 == 0 or ep == epochs - 1:
            print(f"{kind} s{seed} ep {ep} train {float(loss.detach()):.3f} val {v:.3f} best {best:.3f}", flush=True, file=log)
    net.load_state_dict(best_state)
    return net, best


def recs(net, d, kind):
    with torch.no_grad():
        o = net(torch.from_numpy(np.nan_to_num(feats(d, kind)))[None])
    xy, cs = o["xy"][0].numpy(), o["cs"][0].numpy()
    vp, cans, vc = o["lvp"][0].exp().numpy(), o["cans"][0].numpy(), o["lvc"][0].exp().numpy()
    rec = []
    for t in range(len(xy)):
        x = np.r_[xy[t], math.atan2(cs[t, 1], cs[t, 0])]
        m = np.where(d["known"][t][:, None], cans[t], np.nan)
        S = np.stack([np.diag(vc[t, k]) for k in range(4)])
        rec.append((x, np.diag(vp[t]), True, m, S, d["age"][t]))
    return rec


def gt_view(st, rot):
    """Episode file as a dict, gt rotated by 180 deg when rot (for metrics)."""
    e = dict(np.load(epfile(st)))
    if rot:
        g = e["gt_robot_xy_yaw"].copy(); g[:, :2] *= -1; g[:, 2] = wrap(g[:, 2] + np.pi)
        e["gt_robot_xy_yaw"], e["gt_cans_xy"] = g, -e["gt_cans_xy"]
    return e


def evaluate(net, ds, kind):
    eps = [(d["st"], gt_view(d["st"], d["rot"]), None, recs(net, d, kind)) for d in ds]
    return metrics(eps, BAD)


def run_class(make, st, enc, rot):
    """Drive an E3a class (E3aB1 / E3aH1) with raw encoder outputs; rot: world turned 180 deg (goals swapped)."""
    e = np.load(epfile(st))
    o = cache(enc, st)
    T = len(e["action_id"])
    run_class.st = st
    f = make(float(wrap(base_yaw0(e) + (math.pi if rot else 0.0))))
    rec = []
    for t in range(T):
        ix = SWAP if rot else list(range(6))
        inp = {"pos": o["pos"][t][ix], "vis_prob": o["vis"][t][ix], "dist_cls": o["dist"][t][ix],
               "prev_action_id": int(e["action_id"][t - 1]) if t > 0 else 13,
               "prev_amount_cycles": float(e["amount_cycles"][t - 1]) if t > 0 and "amount_cycles" in e.files else 1.0,
               "head_pan_deg": float(e["head_pan_deg"][t]), "head_tilt_deg": float(e["head_tilt_deg"][t])}
        s = f.step(inp)
        rec.append((s["pose_xy_yaw"].astype(float), s["cov_pose"].astype(float), s["pose_valid"],
                    s["cans_world_xy"].astype(float), s["cov_cans_world"].astype(float), s["can_age_steps"]))
    return (st, gt_view(st, rot), None, rec)


def b1_metrics(sts, enc):
    from hexa_e3a_bench import run_episode_cls
    eps = []
    for st in sts:
        e, o, rec = run_episode_cls(st, enc, "home:nopush")
        eps.append((st, e, o, rec))
    return metrics(eps, BAD)


KEYS = ["pose_err_cm_median", "pose_err_cm_p90", "yaw_err_deg_median", "yaw_err_deg_p90", "pose_cov90",
        "pose_err_cm_p90_home", "can_err_cm_median_in_view", "can_err_cm_p90_in_view", "can_err_cm_median_remembered",
        "can_err_cm_p90_remembered", "can_known_share", "can_cov90"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--enc", default="v17t")
    ap.add_argument("--kinds", nargs="+", default=["G1", "G2", "H1"])
    ap.add_argument("--seeds", nargs="+", type=int, default=[0, 1])
    ap.add_argument("--epochs", type=int, default=120)
    ap.add_argument("--test", action="store_true", help="also evaluate on the held-out 28 episodes (once)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--save", action="store_true", help="save the weights to the share (e3a_<kind>_<enc>_s<seed>.pt)")
    ap.add_argument("--hybrid", default="", help="weights file: evaluate E3aB1, E3aH1 (hybrid) and pure H1 on the "
                    "test episodes, upright and turned 180 deg, then exit")
    ap.add_argument("--stack", action="store_true", help="add the planner-stack episodes (sim_s1_v7 + live) to training "
                    "and validation; with --test evaluate E3aB1 / E3aH1 (old s1 weights) / E3aH1 (new) on the 28 old test "
                    "episodes and the held-out live stack series")
    ap.add_argument("--tag", default="h1", help="weights name e3a_<tag>_<enc>_s<seed>.pt with --save")
    ap.add_argument("--weights", default="", help="with --stack --test: evaluate these weights, no training")
    ap.add_argument("--push", action="store_true", help="with --stack: add the push / multi-can sim episodes")
    ap.add_argument("--compare", default="", help="with --stack --test: extra weights to compare (e.g. H2)")
    ap.add_argument("--yvs", type=float, default=1.0, help="yaw_var_scale for the evaluated learned weights")
    ap.add_argument("--live2", action="store_true", help="with --stack: post-calibration split (train + vh2 vf1 vg1 "
                    "vg2, test vg3 vc1)")
    ap.add_argument("--oversample", type=int, default=1, help="repeat post-calibration live train episodes")
    ap.add_argument("--motion2", action="store_true", help="E3aB1 input of post-calibration episodes with the "
                    "motion table measured on vf1 vg1 vg2")
    ap.add_argument("--pan-max", type=float, default=7.5, help="camera sightings used only below this |pan| (deg); "
                    "saved into the weights when not 7.5 (camera-frame encoders, v18c)")
    ap.add_argument("--headlook", action="store_true", help="with --stack: add e3a_stack_sim_v7_headlook (val seed 306)")
    ap.add_argument("--live-all", action="store_true", help="with --live2: also train on vg3 vc1 va1 vb1 vb2 (no live push "
                    "test left; for deployment)")
    ap.add_argument("--stall-keep", type=float, default=1.0, help="share of stalled walk steps (< 0.5 cm by the truth) "
                    "kept in the training sequences (H8: 0.3)")
    ap.add_argument("--hold-out", nargs="*", default=[], help="live series left out of training and every split")
    ap.add_argument("--compare-enc", default="", help="encoder for the --compare weights (default --enc)")
    ap.add_argument("--dry-build", action="store_true", help="with --stack: build the sequences, print counts, no training")
    ap.add_argument("--goal-drop", type=float, default=0.0, help="share of training copies with 1-2 goal-free windows")
    ap.add_argument("--drop-len", nargs=2, type=int, default=[20, 60], help="goal-free window length range (steps)")
    ap.add_argument("--drop-turn", type=float, default=0.8, help="probability a goal-free window is placed over a turn")
    a = ap.parse_args()
    global PAN_MAX, STALL_KEEP, HOLD_OUT, GOAL_DROP, DROP_LEN, DROP_TURN
    GOAL_DROP, DROP_LEN, DROP_TURN = a.goal_drop, tuple(a.drop_len), a.drop_turn
    PAN_MAX = a.pan_max
    STALL_KEEP = a.stall_keep
    HOLD_OUT = tuple(a.hold_out)
    if a.stack:
        return main_stack(a)
    if a.hybrid:
        _, _, te_st = episodes()
        sd = torch.load(a.hybrid, map_location="cpu")
        net = make_net(sd["inp.0.weight"].shape[1]); net.load_state_dict(sd); net.eval()
        for rot in (False, True):
            rows = {"E3aB1": [run_class(lambda y: E3aB1(start="home", yaw0=y), st, a.enc, rot) for st in te_st],
                    "E3aH1": [run_class(lambda y: E3aH1(a.hybrid, yaw0=y), st, a.enc, rot) for st in te_st]}
            res = {k: {m: v for m, v in metrics(eps, BAD).items() if m in KEYS} for k, eps in rows.items()}
            res["H1"] = {m: v for m, v in evaluate(net, [build(st, a.enc, rot) for st in te_st], "H1").items() if m in KEYS}
            for k, v in res.items():
                row = {"kind": k, "rot180": rot, "weights": Path(a.hybrid).name, "enc": a.enc, "test": v}
                print(json.dumps(row), flush=True)
                if a.out:
                    with open(a.out, "a", encoding="utf-8") as f:
                        f.write(json.dumps(row) + "\n")
        return
    tr_st, va_st, te_st = episodes()
    print(f"episodes train {len(tr_st)} val {len(va_st)} test {len(te_st)}", flush=True)
    t0 = time.time()
    rng = np.random.default_rng(123)
    tr_all = []
    for st in tr_st:
        for rot in (False, True):
            for _ in range(2):
                tr_all.append(build(st, a.enc, rot, rng))
    va = [build(st, a.enc) for st in va_st]
    te = [build(st, a.enc) for st in te_st] if a.test else []
    print(f"built in {time.time() - t0:.0f}s", flush=True)
    print("B1 val", json.dumps({k: metrics_b1 for k, metrics_b1 in b1_metrics(va_st, a.enc).items() if k in KEYS}), flush=True)
    for kind in a.kinds:
        tr = [d for d in tr_all if not (kind == "G2" and d["rot"])]
        for seed in a.seeds:
            net, best = train(kind, seed, tr, va, a.epochs, sys.stdout)
            if a.save:
                from netresearch import hexa_percept as hp
                torch.save(net.state_dict(), hp.share_dir() / f"e3a_{kind.lower()}_{a.enc}_s{seed}.pt")
            row = {"kind": kind, "seed": seed, "enc": a.enc, "val_nll": round(best, 4), "n_train": len(tr),
                   "val": {k: v for k, v in evaluate(net, va, kind).items() if k in KEYS}}
            if a.test:
                row["test"] = {k: v for k, v in evaluate(net, te, kind).items() if k in KEYS}
            print(json.dumps(row), flush=True)
            if a.out:
                with open(a.out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")


def main_stack(a):
    tr_st, va_st, te_st = episodes()
    if a.motion2:
        MOTION_ERA.update(on=True, v2=calibrate_post_cal())
        print("post-calibration motion table:", json.dumps(MOTION_ERA["v2"]), flush=True)
    s_tr, s_va, s_te, s_vo, n_sim = stack_episodes(push=a.push, live2=a.live2, headlook=a.headlook, live_all=a.live_all)
    s_tn = stack_episodes.live_new
    print(f"old train {len(tr_st)} val {len(va_st)} test {len(te_st)}; stack train {len(s_tr)} val {len(s_va)} "
          f"live test {len(s_te)} new {len(s_tn)} vo1 {len(s_vo)} (sim manifest {n_sim})", flush=True)
    if a.weights:
        return evaluate_stack(a, Path(a.weights), te_st, s_te, s_vo, s_tn)
    t0 = time.time()
    rng = np.random.default_rng(123)
    rep_ = lambda st: 2 * (a.oversample if post_cal(st) else 1)
    tr = [build(st, a.enc, rot, rng) for st in tr_st + s_tr for rot in (False, True) for _ in range(rep_(st))]
    va = [build(st, a.enc) for st in va_st + s_va]
    print(f"built {len(tr)} train / {len(va)} val sequences in {time.time() - t0:.0f}s", flush=True)
    if GOAL_DROP > 0:
        d = DROP_STATS
        print("goal drop", json.dumps({**d, "masked_share": round(d["masked"] / max(d["frames"], 1), 4),
                                       "turn_share_all": round(d["turns"] / max(d["frames"], 1), 4),
                                       "turn_share_in_windows": round(d["turns_masked"] / max(d["masked"], 1), 4),
                                       "turns_masked_share": round(d["turns_masked"] / max(d["turns"], 1), 4)}), flush=True)
    if a.dry_build:
        return
    old_w = SHARE / f"e3a_h1_{a.enc}_s1.pt"
    best = None
    for seed in a.seeds:
        net, vl = train("H1", seed, tr, va, a.epochs, sys.stdout)
        w = SHARE / f"e3a_{a.tag}_{a.enc}_s{seed}.pt"
        sd = net.state_dict()
        if PAN_MAX != 7.5:
            sd["pan_max"] = torch.tensor(PAN_MAX)
        torch.save(sd, w)
        print(json.dumps({"tag": a.tag, "seed": seed, "val_nll": round(vl, 4), "n_train": len(tr), "weights": w.name}), flush=True)
        if best is None or vl < best[0]:
            best = (vl, w)
    print(f"chosen by val NLL: {best[1].name}", flush=True)
    if a.test:
        evaluate_stack(a, best[1], te_st, s_te, s_vo, s_tn)


def evaluate_stack(a, wbest, te_st, s_te, s_vo, s_tn=()):
    old_w = SHARE / f"e3a_h1_{a.enc}_s1.pt"
    best = (None, wbest)
    sets = {"old28": te_st, "live_stack": s_te, "vo1": s_vo}
    if s_tn:
        sets["live_new"] = list(s_tn)
    if a.live2:
        sets = {"live_push_test": list(s_tn), "live_ab": list(stack_episodes.live_ab), "live_stack": s_te,
                "vo1": s_vo, "old28": te_st}
    elif a.push:                           # first live push_goal series vg1 (HexaPush 3318bd7, driven with H2-s0)
        sets["live_push_vg1"] = VG1
    makers = {"E3aB1": lambda y: E3aB1(start="home", yaw0=y),
              "E3aH1_old": lambda y: E3aH1(str(old_w), yaw0=y, yaw_var_scale=1.0),
              f"E3aH1_{a.tag}": lambda y: E3aH1(str(best[1]), yaw0=y, yaw_var_scale=a.yvs,
                                                motion=motion_for(run_class.st))}
    if a.live2:
        v2 = calibrate_post_cal()
        makers["E3aB1_m2"] = lambda y: E3aB1(start="home", yaw0=y,
                                             motion=v2 if post_cal(run_class.st) else MOTION_B1)
    if not old_w.exists():
        makers.pop("E3aH1_old")
    if PAN_MAX != 7.5:
        makers["E3aB1_pan"] = lambda y: E3aB1(start="home", yaw0=y, pan_max=PAN_MAX)
    encs = {k: a.enc for k in makers}
    if a.compare:
        k = f"E3aH1_{Path(a.compare).stem}"
        makers[k] = lambda y: E3aH1(a.compare, yaw0=y, yaw_var_scale=a.yvs)
        encs[k] = a.compare_enc or a.enc
        if a.compare_enc and a.compare_enc != a.enc:
            makers["E3aB1_" + a.compare_enc] = makers["E3aB1"]
            encs["E3aB1_" + a.compare_enc] = a.compare_enc
    for sname, sts in sets.items():
        if not sts:
            continue
        for rot in ((False, True) if sname == "old28" else (False,)):
            for k, mk in makers.items():
                m = metrics([run_class(mk, st, encs[k], rot) for st in sts], BAD)
                row = {"set": sname, "rot180": rot, "kind": k, "weights": best[1].name, "enc": encs[k], "n_eps": len(sts),
                       "pan_max": PAN_MAX,
                       "test": {x: v for x, v in m.items() if x in KEYS}}
                print(json.dumps(row), flush=True)
                if a.out:
                    with open(a.out, "a", encoding="utf-8") as f:
                        f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
