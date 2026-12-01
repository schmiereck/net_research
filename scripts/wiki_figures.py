"""Figures for the project wiki (PNG, light surface). Numbers come from the result files named in each function.

    python scripts/wiki_figures.py OUT_DIR
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
S = ["#257de0", "#f47230", "#00b894", "#f2a600"]          # categorical slots 1-4 (validated, light)
INK, INK2, GRID, SURF = "#191919", "#666666", "#e6e6e6", "#ffffff"

plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.edgecolor": GRID, "figure.facecolor": SURF,
                     "axes.facecolor": SURF, "savefig.facecolor": SURF})


def style(ax):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    ax.yaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def jl(name):
    return [json.loads(l) for l in open(RES / name, encoding="utf-8")]


def grouped(ax, groups, series, values, colors, fmt="{:.2f}"):
    n = len(series)
    w = 0.8 / n
    x = np.arange(len(groups))
    for i, (name, c) in enumerate(zip(series, colors)):
        v = values[i]
        bars = ax.bar(x + (i - (n - 1) / 2) * w, v, w * 0.92, color=c, label=name, edgecolor=SURF, linewidth=1)
        for b, val in zip(bars, v):
            ax.text(b.get_x() + b.get_width() / 2, val + (0.015 if val >= 0 else -0.06), fmt.format(val),
                    ha="center", va="bottom", fontsize=8, color=INK2)
    ax.set_xticks(x, groups)


def capturego_ladder(out):
    """results/capturego.jsonl: mean score over the 6 nets and seeds, cursor vs numbered points."""
    d = defaultdict(list)
    for r in jl("capturego.jsonl"):
        d[r["task"]].append(r["score"])
    rungs = [("_rand", "Zufallsgegner"), ("", "Suche Tiefe 1"), ("_hard", "Suche Tiefe 2")]
    cur = [np.mean(d["capturego" + k]) for k, _ in rungs]
    num = [np.mean(d["capturego_num" + k]) for k, _ in rungs]
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    style(ax)
    grouped(ax, [n for _, n in rungs], ["mit Cursor", "Stelle direkt nennen"], [cur, num], S[:2])
    ax.set_ylim(0, 1.25)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("Score (0 = Zufall, 1 = Experte)")
    ax.set_title("Capture-Go: Cursor gegen nummerierte Stellen", loc="left", fontsize=11, color=INK)
    ax.legend(frameon=False, loc="upper left", ncol=2)
    fig.tight_layout()
    fig.savefig(out / "capturego_ladder.png", dpi=150)


def capturego_world(out):
    """results/cg_world.jsonl: board reader on predicted latents after k rounds (random opponent)."""
    rows = jl("cg_world.jsonl")
    ks = [1, 2, 3, 4]

    def mean(variant, key):
        return [np.mean([r["rand"][str(k)][key] for r in rows if r["variant"] == variant]) for k in ks]

    lines = [("abgerollt gelernt", mean("unroll", "pred"), S[0]), ("Einzelschritt", mean("one", "pred"), S[1]),
             ("ohne Modell (Brett bleibt)", mean("one", "copy"), S[2]),
             ("echtes Latent (Obergrenze)", mean("one", "true"), S[3])]
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    style(ax)
    ends = sorted(((v[-1], name) for name, v, _ in lines), reverse=True)
    ypos, last = {}, None
    for val, name in ends:                                   # end labels at least 0.022 apart
        y = val if last is None else min(val, last - 0.022)
        ypos[name], last = y, y
    for name, v, c in lines:
        ax.plot(ks, v, color=c, lw=2, marker="o", ms=5, markeredgecolor=SURF, markeredgewidth=1.5, label=name)
        ax.text(4.12, ypos[name], f"{name}  {v[-1]:.2f}", va="center", fontsize=8, color=INK2)
    ax.set_xticks(ks, [f"{k}" for k in ks])
    ax.set_xlabel("Runden vorausgesagt")
    ax.set_ylabel("Brett richtig gelesen")
    ax.set_xlim(0.8, 6.3)
    ax.set_ylim(0.6, 1.02)
    ax.set_title("G1: Weltmodell im Latent (Zufallsgegner)", loc="left", fontsize=11, color=INK)
    ax.legend(frameon=False, loc="lower left", fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "capturego_world.png", dpi=150)


def capturego_players(out):
    """results/cg_value*.jsonl: mean return against the random opponent (mean over seeds)."""
    def m(name, player, **flt):
        v = [r["play_rand"][player]["ret"] for r in jl(name) if all(r.get(k) == x for k, x in flt.items())
             and player in r["play_rand"]]
        return float(np.mean(v))

    items = [("zufällig", m("cg_value.jsonl", "random")),
             ("G2: Vorausschau, V lernt auswendig", m("cg_value.jsonl", "look")),
             ("G2c: Vorausschau, Karten-Kopf", m("cg_value_c.jsonl", "look", tactics="map")),
             ("G2b: Vorausschau, V regularisiert", m("cg_value_b.jsonl", "look", eps=0.4)),
             ("G2b: Vorausschau mit Regel-Taktik", m("cg_value_b.jsonl", "look_rules", eps=0.4)),
             ("waches Netz (layer_s)", m("cg_value.jsonl", "wake")),
             ("Experte (Suche Tiefe 3)", m("cg_value.jsonl", "expert"))]
    fig, ax = plt.subplots(figsize=(6.8, 3.6))
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    y = np.arange(len(items))[::-1]
    v = [x for _, x in items]
    ax.barh(y, v, 0.6, color=S[0], edgecolor=SURF)
    for yi, val in zip(y, v):
        ax.text(val + (0.02 if val >= 0 else -0.02), yi, f"{val:+.2f}", va="center",
                ha="left" if val >= 0 else "right", fontsize=8, color=INK2)
    ax.axvline(0, color=INK2, lw=0.8)
    ax.set_yticks(y, [n for n, _ in items])
    ax.set_xlim(-1.0, 1.15)
    ax.set_xticks([-1, -0.5, 0, 0.5, 1])
    ax.set_xlabel("mittlere Rendite (+1 Sieg, −1 Niederlage)")
    ax.set_title("G2: Spieler gegen den Zufallsgegner", loc="left", fontsize=11, color=INK)
    fig.tight_layout()
    fig.savefig(out / "capturego_players.png", dpi=150)


def latent_loop(out):
    """Stage 2a (results/latent_loop.jsonl) and 2b live (results/robot_live_eye.jsonl): near after 3 steps,
    held-out half of the visual field."""
    off = defaultdict(list)
    for r in jl("latent_loop.jsonl"):
        for k, key in (("loop_base", "base"), ("loop_oracle", "oracle"), ("rls_direct", "rls_direct"),
                       ("learn1_fam", "learn1_fam"), ("learn1_meta", "learn1_meta")):
            x = r.get(k)
            if isinstance(x, dict):
                x = x.get("loop", x)
                if "near_held" in x:
                    off[key].append(x["near_held"][2])
    live = defaultdict(list)
    for r in jl("robot_live_eye.jsonl"):
        live[(r["source"], r["cond"])].append(r["near_held"][2])
    keys = [("base", "ohne Anpassung"), ("rls_direct", "direktes Training"), ("learn1_fam", "Träume (Suche)"),
            ("learn1_meta", "Träume (gelernt)"), ("oracle", "Orakel")]
    vals = [[np.mean(off[k]) for k, _ in keys], [np.mean(live[(k, "static")]) for k, _ in keys],
            [np.mean(live[(k, "near")]) for k, _ in keys]]
    fig, ax = plt.subplots(figsize=(7.2, 3.5))
    style(ax)
    grouped(ax, [n for _, n in keys], ["gespeicherte Bilder (2a)", "live, Arm ruhig (2b)",
                                        "live, Hand am Ziel (2b)"], vals, S[:3])
    ax.set_ylim(0, 1.25)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("Blick am Würfel nach 3 Schritten")
    ax.set_title("Träume im Latent: Blick in der nie gesehenen Hälfte", loc="left", fontsize=11, color=INK)
    ax.legend(frameon=False, loc="upper left", ncol=3, fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "latent_loop.png", dpi=150)


def arm_live(out):
    """results/robot_live_arm.jsonl: hand above the cube at the end, live in MuJoCo (200 scenes, 10 steps)."""
    rows = {r["kind"]: r for r in jl("robot_live_arm.jsonl") if not r.get("tag")}
    items = [("zufällig", "random"), ("Vorausschau 1 Schritt", "look1"), ("Vorausschau 2 Schritte", "look2"),
             ("Vorausschau 3 Schritte", "look3"), ("waches Netz", "wake"), ("Experte (wahrer Versatz)", "expert")]
    fig, ax = plt.subplots(figsize=(6.8, 3.2))
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(length=0)
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    y = np.arange(len(items))[::-1]
    v = [rows[k]["success_end"] for _, k in items]
    ax.barh(y, v, 0.6, color=S[0], edgecolor=SURF)
    for yi, val in zip(y, v):
        ax.text(val + 0.01, yi, f"{val:.3f}", va="center", fontsize=8, color=INK2)
    ax.set_yticks(y, [n for n, _ in items])
    ax.set_xlim(0, 1.12)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xlabel("Hand am Ende über dem Würfel (< 1,5 cm), 200 frische Szenen")
    ax.set_title("Arm live in MuJoCo: Planen im Latent", loc="left", fontsize=11, color=INK)
    fig.tight_layout()
    fig.savefig(out / "arm_live.png", dpi=150)


def arm_heldout(out):
    """results/robot_live_arm.jsonl: never-practised side (hand starts left of the cube), R3 - R5, live.
    R5: the wake head is D (distilled in sleep from the R4 planner), the look-ahead bar is its teacher (R4 look3)."""
    rows = {(r.get("tag"), r["kind"]): r for r in jl("robot_live_arm.jsonl")}
    tags = [("r3_side", "R3\nalles einseitig"), ("r3b_broad", "R3b\nWahrnehmung breit"),
            ("r3c_babble", "R3c\n+ Bewegung breit,\nWert aus Träumen"), ("r3d_babble_s", "R3d\n+ Erfolg breit"),
            ("r4_rand", "R4\nnur Zufalls-\nBewegen"), ("r5_real_s0", "R5\nPlaner im Schlaf\nin den Kopf")]
    teacher = {"r5_real_s0": "r4_rand"}
    wake = [rows[(t, "wake")]["held"]["success_end"] for t, _ in tags]
    look = [rows[(teacher.get(t, t), "look3")]["held"]["success_end"] for t, _ in tags]
    fig, ax = plt.subplots(figsize=(9.4, 3.6))
    style(ax)
    grouped(ax, [n for _, n in tags], ["wacher Kopf (R3–R4 nur rechts geübt, R5 im Schlaf vom Planer gelernt)",
                                       "Vorausschau 3 Schritte im Latent"],
            [wake, look], S[:2])
    ax.set_ylim(0, 1.25)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("am Ende über dem Würfel")
    ax.set_title("Nie geübte Seite (Hand startet links), live in MuJoCo", loc="left", fontsize=11, color=INK)
    ax.legend(frameon=False, loc="upper left", ncol=2, fontsize=8)
    ax.tick_params(axis="x", labelsize=8)
    fig.tight_layout()
    fig.savefig(out / "arm_heldout.png", dpi=150)


def arm_nights(out):
    """results/robot_live_arm.jsonl, R6: success on the never-practised side after each night (mean of seeds 0, 1;
    live 100 scenes per side) and while acting by day with 30 % random actions (between the nights)."""
    rows = {(r.get("tag"), r["kind"]): r for r in jl("robot_live_arm.jsonl")}
    m = lambda tag, kind, side: np.mean([rows[(tag.format(s=s), kind)][side]["success_end"] for s in (0, 1)])
    n = np.arange(5)
    d_held = [m(f"r6_n{k}_s{{s}}", "wake", "held") for k in n]
    l_held = [m(f"r6_n{k}_s{{s}}", "look3", "held") for k in n]
    d_seen = [m(f"r6_n{k}_s{{s}}", "wake", "seen") for k in n]
    day = [m(f"r6_day{k}_s{{s}}", "wake", "held") for k in range(1, 5)]
    fig, ax = plt.subplots(figsize=(7.4, 3.6))
    style(ax)
    ax.plot(n, d_seen, color=S[2], lw=2, marker="o", ms=6, label="schneller Kopf D, geübte Seite")
    ax.plot(n, l_held, color=S[1], lw=2, marker="o", ms=6, label="Vorausschau 3 Schritte, nie geübte Seite")
    ax.plot(n, d_held, color=S[0], lw=2, marker="o", ms=6, label="schneller Kopf D, nie geübte Seite")
    ax.plot(n[:-1] + 0.5, day, color=S[3], lw=2, ls="--", marker="s", ms=6,
            label="am Tag mit 30 % Zufall, nie geübte Seite")
    for x, v in ((0, d_held[0]), (1, d_held[1]), (4, d_held[4])):
        ax.text(x + 0.08, v - 0.07, f"{v:.2f}", fontsize=8, color=INK2)
    ax.set_xticks(n, [f"Nacht {k}" for k in n])
    ax.set_ylim(0, 1.25)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("am Ende über dem Würfel")
    ax.set_title("R6: Schlaf über mehrere Nächte mit eigener Erfahrung (live, Mittel 2 Seeds)", loc="left",
                 fontsize=11, color=INK)
    ax.legend(frameon=False, loc="upper left", ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "arm_nights.png", dpi=150)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for f in (capturego_ladder, capturego_world, capturego_players, latent_loop, arm_live, arm_heldout, arm_nights):
        f(out)
        print("ok", f.__name__)
