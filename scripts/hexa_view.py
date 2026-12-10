"""Look around in the HexaPush simulation (user wish 2026-12-05): a small Tk window with
    left   the robot's head camera (640x480, as the sim renders it) and below it the retina the nets see
           (periphery 16x16, fovea 48x48, upscaled)
    right  a free overview camera: drag with the left mouse button = orbit, right button = shift, wheel = zoom

Keys (focus in the window):
    Up / Down          FORWARD / BACKWARD (one gait action of the sim, with slip and noise, as in training)
    Left / Right       TURN_LEFT / TURN_RIGHT
    Shift + arrows     move the robot freely without the gait (2 cm / 5 deg), to look around
    q / e              LOOK_LEFT / LOOK_RIGHT (head pan), d = LOOK_DOWN, h = LOOK_HOME
    n                  new scene (next seed), r = same scene again
    p                  save PNGs of both views to results/hexa_view/
Buttons: scene options (can look, scene look = clutter beyond the rails + random goal boards, real look = patterned
walls, furniture near the table, extra cans, camera blur / double image / noise / JPEG), task, seed,
"3D viewer" opens MuJoCo's own viewer on the same scene (free flight, its own window).

    .venv/Scripts/python.exe scripts/hexa_view.py [--seed 7] [--task 0] [--scene-look] [--can-look] [--real-look]
"""
import argparse
import math
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image, ImageTk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netresearch.hexa_world import HEXAPUSH  # noqa: E402

sys.path.insert(0, str(HEXAPUSH))
from sim.hexapush_sim import HexaPushSim, Randomization, SimConfig  # noqa: E402
from sim.safety_detector import (  # noqa: E402
    ACTION_BACKWARD as BACKWARD, ACTION_FORWARD as FORWARD, ACTION_LOOK_DOWN as LOOK_DOWN,
    ACTION_LOOK_HOME as LOOK_HOME, ACTION_LOOK_LEFT as LOOK_LEFT, ACTION_LOOK_RIGHT as LOOK_RIGHT, ACTION_NAMES,
    ACTION_TURN_LEFT as TURN_LEFT, ACTION_TURN_RIGHT as TURN_RIGHT,
)
OV_W, OV_H = 640, 480


def make_sim(seed, task, can_look, scene_look, real_look=False):
    # Dosen-Look wie generate --can-look --can-rubber (Nutzer 2026-12-10): echte Farben, Metallring, zwei schmale gelbe
    # Gummiringe; die breiten Zufallsbaender (bis Encoder v15 im Training) sind hier aus
    R = Randomization(can_bands_p=0.0, can_rubber_p=1.0 if can_look else 0.0, can_real_rgb_p=0.7 if can_look else 0.0,
                      can_light_lid_p=0.0, can_rim_p=0.9 if can_look else 0.0,
                      clutter_p=0.8 if scene_look or real_look else 0.0,
                      goal_look_p=0.8 if scene_look or real_look else 0.0, real_look_p=0.9 if real_look else 0.0,
                      camera_look=real_look)
    sim = HexaPushSim(SimConfig(rand=R, max_steps=10_000), seed=seed)
    obs = sim.reset(task)
    return sim, obs


def native(a):
    """MuJoCo's own viewer on the same scene (blocks until its window is closed)."""
    import mujoco.viewer
    sim, _ = make_sim(a.seed, a.task, a.can_look, a.scene_look, a.real_look)
    mujoco.viewer.launch(sim.model, sim.data)


class View:
    def __init__(self, a):
        self.a = a
        self.root = tk.Tk()
        self.root.title("HexaPush Sim")
        self.seed = tk.IntVar(value=a.seed)
        self.task = tk.IntVar(value=a.task)
        self.can_look = tk.BooleanVar(value=a.can_look)
        self.scene_look = tk.BooleanVar(value=a.scene_look)
        self.real_look = tk.BooleanVar(value=a.real_look)
        bar = tk.Frame(self.root)
        bar.pack(fill="x")
        tk.Label(bar, text="Seed").pack(side="left")
        tk.Spinbox(bar, from_=0, to=10**6, width=7, textvariable=self.seed, command=self.new_scene).pack(side="left")
        tk.Label(bar, text=" Task").pack(side="left")
        tk.Spinbox(bar, from_=0, to=7, width=2, textvariable=self.task, command=self.new_scene).pack(side="left")
        tk.Checkbutton(bar, text="Dosen-Look", variable=self.can_look, command=self.new_scene).pack(side="left")
        tk.Checkbutton(bar, text="Szenen-Look", variable=self.scene_look, command=self.new_scene).pack(side="left")
        tk.Checkbutton(bar, text="Echt-Look", variable=self.real_look, command=self.new_scene).pack(side="left")
        tk.Button(bar, text="Neue Szene (n)", command=self.next_scene).pack(side="left")
        tk.Button(bar, text="PNG speichern (p)", command=self.save).pack(side="left")
        tk.Button(bar, text="3D-Viewer", command=self.open_native).pack(side="left")
        body = tk.Frame(self.root)
        body.pack()
        left = tk.Frame(body)
        left.grid(row=0, column=0, sticky="n")
        self.eye_lbl = tk.Label(left)
        self.eye_lbl.pack()
        self.ret_lbl = tk.Label(left)
        self.ret_lbl.pack()
        self.ov_lbl = tk.Label(body)
        self.ov_lbl.grid(row=0, column=1, sticky="n")
        self.status = tk.Label(self.root, anchor="w", justify="left", font=("Consolas", 10))
        self.status.pack(fill="x")
        tk.Label(self.root, anchor="w", justify="left", fg="#555",
                 text="Pfeile: Gang-Aktion  |  Shift+Pfeile: frei bewegen  |  q/e: Kopf links/rechts, d: runter, "
                      "h: Kopf home  |  n: neue Szene, r: neu laden, p: PNG  |  Uebersicht: Maus ziehen/rechts/Rad"
                 ).pack(fill="x")
        for k, f in {"<Up>": lambda e: self.act(FORWARD), "<Down>": lambda e: self.act(BACKWARD),
                     "<Left>": lambda e: self.act(TURN_LEFT), "<Right>": lambda e: self.act(TURN_RIGHT),
                     "<Shift-Up>": lambda e: self.nudge(0.02, 0), "<Shift-Down>": lambda e: self.nudge(-0.02, 0),
                     "<Shift-Left>": lambda e: self.nudge(0, 5), "<Shift-Right>": lambda e: self.nudge(0, -5),
                     "q": lambda e: self.act(LOOK_LEFT), "e": lambda e: self.act(LOOK_RIGHT),
                     "d": lambda e: self.act(LOOK_DOWN), "h": lambda e: self.act(LOOK_HOME),
                     "n": lambda e: self.next_scene(), "r": lambda e: self.new_scene(), "p": lambda e: self.save()
                     }.items():
            self.root.bind(k, f)
        self.ov_lbl.bind("<ButtonPress-1>", self.press)
        self.ov_lbl.bind("<ButtonPress-3>", self.press)
        self.ov_lbl.bind("<B1-Motion>", lambda e: self.drag(e, "orbit"))
        self.ov_lbl.bind("<B3-Motion>", lambda e: self.drag(e, "pan"))
        self.ov_lbl.bind("<MouseWheel>", self.wheel)
        self.sim = None
        self.ov_cam = mujoco.MjvCamera()
        self.ov_cam.lookat[:] = (0.0, 0.0, 0.0)
        self.ov_cam.distance, self.ov_cam.azimuth, self.ov_cam.elevation = 1.9, 90.0, -55.0
        self.last = "-"
        self.new_scene()

    # ------------------------------------------------------------ scene
    def next_scene(self):
        self.seed.set(self.seed.get() + 1)
        self.new_scene()

    def new_scene(self):
        if self.sim is not None:
            self.ov_r.close()
            self.sim.close()
        self.sim, self.obs = make_sim(self.seed.get(), self.task.get(), self.can_look.get(), self.scene_look.get(),
                                     self.real_look.get())
        self.ov_r = mujoco.Renderer(self.sim.model, OV_H, OV_W)
        self.last = "reset"
        self.draw()

    def open_native(self):
        args = [sys.executable, str(Path(__file__).resolve()), "--native", "--seed", str(self.seed.get()),
                "--task", str(self.task.get())]
        args += ["--can-look"] if self.can_look.get() else []
        args += ["--scene-look"] if self.scene_look.get() else []
        args += ["--real-look"] if self.real_look.get() else []
        subprocess.Popen(args)

    # ------------------------------------------------------------ robot
    def act(self, action):
        self.obs, done, reason = self.sim.step(action)
        self.last = ACTION_NAMES[action] + (f"  (Episode zu Ende: {reason})" if done else "")
        self.draw()

    def nudge(self, fwd, yaw_deg):
        x, y, yaw = self.sim.robot_pose()
        self.sim.set_robot_pose(x + fwd * math.cos(yaw), y + fwd * math.sin(yaw), yaw + math.radians(yaw_deg))
        self.obs = self.sim._observe(0)
        self.last = "frei bewegt"
        self.draw()

    # ------------------------------------------------------------ overview camera
    def press(self, e):
        self.mx, self.my = e.x, e.y

    def drag(self, e, mode):
        dx, dy = e.x - self.mx, e.y - self.my
        self.mx, self.my = e.x, e.y
        c = self.ov_cam
        if mode == "orbit":
            c.azimuth -= dx * 0.4
            c.elevation = float(np.clip(c.elevation - dy * 0.4, -89, -5))
        else:
            az = math.radians(c.azimuth)
            s = c.distance * 0.0015
            c.lookat[0] += s * (-dx * math.sin(az) + dy * math.cos(az))
            c.lookat[1] += s * (dx * math.cos(az) + dy * math.sin(az))
        self.draw_overview()

    def wheel(self, e):
        self.ov_cam.distance = float(np.clip(self.ov_cam.distance * (0.9 if e.delta > 0 else 1.1), 0.15, 5.0))
        self.draw_overview()

    # ------------------------------------------------------------ drawing
    def draw_overview(self):
        self.ov_r.update_scene(self.sim.data, camera=self.ov_cam)
        self.ov_img = self.ov_r.render()
        self.ov_tk = ImageTk.PhotoImage(Image.fromarray(self.ov_img))
        self.ov_lbl.configure(image=self.ov_tk)

    def draw(self):
        self.eye_img = self.sim.render_rgb()
        self.eye_tk = ImageTk.PhotoImage(Image.fromarray(self.eye_img))
        self.eye_lbl.configure(image=self.eye_tk)
        per = np.transpose(self.obs["periph_rgb"], (1, 2, 0))
        fov = np.transpose(self.obs["fovea_rgb"], (1, 2, 0))
        per = np.kron(per, np.ones((10, 10, 1), np.uint8))          # 16 -> 160
        fov = np.kron(fov, np.ones((3, 3, 1), np.uint8))            # 48 -> 144
        gap = np.full((160, 12, 3), 240, np.uint8)
        fov = np.pad(fov, ((8, 8), (0, 0), (0, 0)), constant_values=240)
        self.ret_img = np.concatenate([per, gap, fov], 1)
        self.ret_tk = ImageTk.PhotoImage(Image.fromarray(self.ret_img))
        self.ret_lbl.configure(image=self.ret_tk)
        self.draw_overview()
        s = self.sim
        x, y, yaw = s.robot_pose()
        tc, tg = s.target_can, s.target_goal
        self.status.configure(text=(
            f"Aktion: {self.last}   Schritt {s.t}   Roboter x={x:+.2f} y={y:+.2f} m  yaw={math.degrees(yaw):+.0f} Grad   "
            f"Kopf pan={s.pan:+.0f} tilt={s.tilt:+.0f}\n"
            f"Aufgabe {s.task_id}: Dose {tc} -> Tor {'A (Schachbrett, x=-0.75)' if tg == 0 else 'B (Zielscheibe, x=+0.75)'}"
            f"   Safety-Bits {int(self.obs['safety_bits']):04b}   Links: Kopfkamera; darunter Retina "
            f"(Peripherie 16x16, Fovea 48x48)"))

    def save(self):
        out = ROOT / "results" / "hexa_view"
        out.mkdir(parents=True, exist_ok=True)
        stem = f"seed{self.seed.get()}_task{self.task.get()}_t{self.sim.t}_{time.strftime('%H%M%S')}"
        Image.fromarray(self.eye_img).save(out / f"{stem}_kopf.png")
        Image.fromarray(self.ov_img).save(out / f"{stem}_uebersicht.png")
        Image.fromarray(self.ret_img).save(out / f"{stem}_retina.png")
        self.last = f"gespeichert: {out / stem}_*.png"
        self.draw()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--task", type=int, default=0)
    ap.add_argument("--can-look", action="store_true")
    ap.add_argument("--scene-look", action="store_true")
    ap.add_argument("--real-look", action="store_true", help="patterned walls, furniture, extra cans, camera blur / noise")
    ap.add_argument("--native", action="store_true", help="only MuJoCo's own viewer")
    a = ap.parse_args()
    if a.native:
        native(a)
    else:
        View(a).root.mainloop()


if __name__ == "__main__":
    main()
