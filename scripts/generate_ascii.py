"""VOID://SYSTEM - one unbroken ASCII camera move, cut to a 75 BPM pulse.

    beat  0  title card           beat  8  pull back: it is someone's screen
    beat  3  the name is drawn in beat 11  what they make leaves the screen
    beat  4  through the ring     beat 15  its light comes down as the name
    beat  7  dark: a command      beat 20  title card again (seamless loop)

    python3 -m pip install Pillow numpy
    python3 scripts/generate_ascii.py           # writes assets/void-orbit.webp
    python3 scripts/generate_ascii.py --still   # prints the ring as text
"""
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUTPUT = Path(__file__).resolve().parent.parent / "assets" / "void-orbit.webp"

CELL_W, CELL_H = 8, 16
COLS, ROWS = 120, 40
WIDTH, HEIGHT = COLS * CELL_W, ROWS * CELL_H

FRAME_MS = 50
FRAMES_PER_BEAT = 16  # 16 x 50 ms = one beat at 75 BPM
BEATS = 20
FRAMES = BEATS * FRAMES_PER_BEAT

BG, FG = (8, 10, 13), (240, 243, 247)  # #080A0D, silver white
GRAYS = 16

SOLID = " .,:-=+*#%@"
CURLY = " .~cceoss3S&8@"  # round letters for the hair
FOCAL = 600
TUBE = 0.30

GLYPHS = {
    "B": ("### ", "#  #", "### ", "#  #", "### "),
    "A": (" ## ", "#  #", "####", "#  #", "#  #"),
    "T": ("###", " # ", " # ", " # ", " # "),
    "D": ("### ", "#  #", "#  #", "#  #", "### "),
    "O": (" ## ", "#  #", "#  #", "#  #", " ## "),
    "R": ("### ", "#  #", "### ", "# # ", "#  #"),
    "J": ("  ##", "   #", "   #", "#  #", " ## "),
    "S": (" ###", "#   ", " ## ", "   #", "### "),
    ".": (" ", " ", " ", " ", "#"),
}
NAME, NAME_X, NAME_Y = "BATDORJ.S", 24, 416
UNIT_W, UNIT_H = 22, 24  # one block of a letter
TILE_W, TILE_H = UNIT_W // 2, UNIT_H // 2

CARD = [  # x, y, brightness, text
    (24, 24, 255, "VOID://SYSTEM"),
    (24, 48, 120, "GNU/LINUX"),
    (24, 72, 120, "PERSONAL WORKSTATION"),
    (24, 96, 120, "UB/MN"),
    (24, 560, 185, "DATA SCIENCE / CREATIVE TECHNOLOGY / VISUAL DESIGN"),
    (24, 596, 185, "root@batdorj:~$"),
    (792, 596, 120, "VERSION 01.0"),
]
BOOT = [(12, "SYSTEM INITIALIZED"), (13, "CREATIVE ENGINE LOADED"), (14, "DATA MODULE CONNECTED")]
PROMPT, COMMAND = "root@batdorj:~$ ", "./initialize.sh"
rng = random.Random(11)
STARS = [(rng.uniform(-9, 9), rng.uniform(-6, 6), rng.random(), rng.random()) for _ in range(150)]


def make_sparks():
    """Split the name into small tiles; each one travels on its own."""
    sparks, left = [], NAME_X
    for letter in NAME:
        for y, line in enumerate(GLYPHS[letter]):
            for x, pixel in enumerate(line):
                if pixel == "#":
                    for i in range(4):
                        sparks.append((left + x * UNIT_W + i % 2 * TILE_W, NAME_Y + y * UNIT_H + i // 2 * TILE_H,
                                       rng.random(), rng.uniform(0, math.tau), rng.uniform(0.75, 1.1)))
        left += (len(GLYPHS[letter][0]) + 1) * UNIT_W
    return sparks


SPARKS = make_sparks()

# The characters they type: launch beat, place on the screen, landing angle, glyph.
THREADS = [(rng.uniform(10.2, 14.3), rng.uniform(-0.28, 0.28), rng.uniform(-0.2, 0.2),
            rng.uniform(0, math.tau), rng.choice("{}[]()<>/=+*;:01$#&ABDORTJS")) for _ in range(150)]


# ---------------------------------------------------------------- timing

def ramp(beat, start, end):
    """Smootherstep from 0 to 1: starts and stops without a jolt."""
    t = max(0.0, min(1.0, (beat - start) / (end - start)))
    return t * t * t * (t * (6 * t - 15) + 10)


def mix(a, b, t):
    return a + (b - a) * t


def pulse_at(beat):
    """A heartbeat: quick swell, long release, stronger on the bar."""
    t = beat % 1
    accent = 1 if int(beat) % 4 == 0 else 0.65
    return accent * min(1, t / 0.12) * math.exp(-2.6 * max(0, t - 0.12))


def ring_pose(beat):
    """Where the ring sits: distance, screen centre and tilt."""
    if beat < 8:
        push = ramp(beat, 3, 8.2)
        distance = 4.2 - 8.5 * push
        centre = ramp(beat, 2.8, 5)
        x, y = mix(690, 480, centre), mix(196, 320, centre)
        lean = 1 - ramp(beat, 2.6, 5)
    else:
        near = ramp(beat, 9.8, 15.6)
        distance = math.exp(mix(math.log(70), math.log(4.2), near))
        sx, sy = project(beat, SCREEN)
        rise = ramp(beat, 10.6, 15.6)
        x, y = mix(sx, 690, rise), mix(sy, 196, ramp(beat, 10.2, 15.2))
        lean = ramp(beat, 11.5, 17)
    phase = math.tau * beat / BEATS
    tilt = (-0.62 + 0.22 * math.sin(phase * 2)) * lean
    yaw = 0.55 * math.cos(phase) * lean
    return distance, x, y, tilt, yaw


# ---------------------------------------------------------------- light

def ring_light(beat, pulse):
    """Ray-march the ring; returns brightness (0 to 1) for every cell."""
    distance, cx, cy, tilt, yaw = ring_pose(beat)
    if distance < -1.4:
        return np.zeros((ROWS, COLS))
    xs = (np.arange(COLS * 2) + 0.5) * CELL_W / 2 - cx
    ys = (np.arange(ROWS * 2) + 0.5) * CELL_H / 2 - cy
    px, py = np.meshgrid(xs / FOCAL, -ys / FOCAL)
    rays = np.stack([px, py, np.ones_like(px)], -1).reshape(-1, 3)
    rays /= np.linalg.norm(rays, axis=1, keepdims=True)

    ct, st, cw, sw = math.cos(tilt), math.sin(tilt), math.cos(yaw), math.sin(yaw)
    turn = (np.array([[1, 0, 0], [0, ct, -st], [0, st, ct]])
            @ np.array([[cw, 0, sw], [0, 1, 0], [-sw, 0, cw]]))
    rays = rays @ turn.T
    eye = turn @ np.array([0, 0, -distance])
    lamp = turn @ np.array([-0.45, 0.75, -0.5])

    start = max(0.0, distance - 1.5)
    travel = np.full(len(rays), start)
    closest = np.full(len(rays), 9.0)
    for _ in range(36):
        p = eye + rays * travel[:, None]
        gap = np.hypot(np.hypot(p[:, 0], p[:, 1]) - 1, p[:, 2]) - TUBE
        closest = np.minimum(closest, gap)
        travel += np.clip(gap, 0, 2) * 0.95
    hit = gap < 0.015

    around = np.hypot(p[:, 0], p[:, 1]) + 1e-9
    normal = np.stack([p[:, 0] * (1 - 1 / around), p[:, 1] * (1 - 1 / around), p[:, 2]], -1) / TUBE
    facing = np.clip(-(normal * rays).sum(1), 0, 1)
    diffuse = np.clip(normal @ lamp, 0, 1)
    theta = np.arctan2(p[:, 1], p[:, 0])
    # Currents of light run round the ring, so its spin is visible.
    current = 0.5 + 0.5 * np.sin(theta * 3 - math.tau * beat / 4 + 2.2 * normal[:, 2])
    shade = 0.10 + 0.74 * diffuse + 0.30 * (1 - facing) ** 2 + 0.24 * current ** 3
    shade *= 0.9 + 0.3 * pulse
    near_fade = np.clip((travel - 0.15) / 0.9, 0, 1)

    halo = (0.13 + 0.13 * pulse) * np.exp(-np.clip(closest, 0, None) * 6)
    light = np.where(hit, shade * near_fade, halo * min(1, max(0, distance + 0.6)))
    light = light.reshape(ROWS, 2, COLS, 2).mean((1, 3))

    if beat > 8:  # far away it is only a star: give it a flare on the beat
        light *= ramp(beat, 10, 10.8)
        star = ramp(beat, 10, 10.8) * (1 - ramp(beat, 11.6, 13))
        gx = np.abs((np.arange(COLS) + 0.5) * CELL_W - cx)
        gy = np.abs((np.arange(ROWS) + 0.5) * CELL_H - cy)
        flare = (np.exp(-gy / 9)[:, None] * np.exp(-gx / (40 + 170 * pulse))[None]
                 + 0.8 * np.exp(-np.hypot(gy[:, None], gx[None]) / (16 + 14 * pulse)))
        light = np.maximum(light, star * flare)
    return np.clip(light, 0, 1)


# ---------------------------------------------------------------- the maker
# Metres: x right, y up from the desk top, z towards the monitor.

SCREEN = np.array([0, 0.38, 0])
SCREEN_HALF = (0.34, 0.25)
TEXTURE = (1056, 776)  # the screen's own pixels; they match the frame in close-up
CAMERA_PATH = np.array([[0, 0.38, -0.386], [0.62, 0.44, -1.02], [1.22, 0.52, -0.90]])


def camera(beat):
    """One move: back from the screen, past the shoulder, round to the side."""
    t = 0.94 * ramp(beat, 8.1, 13.2) + 0.06 * ramp(beat, 10, 17.5)
    a, b, c = CAMERA_PATH
    eye = a * (1 - t) ** 2 + b * 2 * t * (1 - t) + c * t * t
    look = mix(SCREEN, np.array([0, 0.21, -0.40]), t)
    ahead = (look - eye) / np.linalg.norm(look - eye)
    right = np.cross([0, 1, 0], ahead)
    right /= np.linalg.norm(right)
    return eye, np.array([right, np.cross(ahead, right), ahead]), mix(480, 312, t), mix(320, 405, t)


def project(beat, point):
    eye, basis, cx, cy = camera(beat)
    x, y, z = basis @ (np.asarray(point) - eye)
    return cx + FOCAL * x / z, cy - FOCAL * y / z


def capsule(p, a, b, radius):
    a, b = np.asarray(a, float), np.asarray(b, float)
    along = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(p - a - along[:, None] * (b - a), axis=1) - radius


def box(p, centre, half, rounding=0.01):
    q = np.abs(p - np.asarray(centre)) - np.asarray(half) + rounding
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - rounding


def disc(p, centre, radius, half):
    d = np.stack([np.hypot(p[:, 0] - centre[0], p[:, 2] - centre[2]) - radius,
                  np.abs(p[:, 1] - centre[1]) - half], 1)
    return np.minimum(d.max(1), 0) + np.linalg.norm(np.maximum(d, 0), axis=1)


def blend(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def make_curls():
    """Loose curls over the crown, back and sides; the face and ears stay clear."""
    curls, count = [], 64
    for i in range(count):
        y = 1 - 2 * (i + 0.5) / count
        ring, turn = math.sqrt(1 - y * y), i * math.pi * (3 - math.sqrt(5))
        x, z = ring * math.cos(turn), ring * math.sin(turn)
        face = z > 0.30 and y < 0.42
        ear = abs(x) > 0.72 and y < 0.30 and z > -0.45
        if y > -0.62 and not face and not ear:
            reach = rng.uniform(0.118, 0.172)
            curls.append((x * reach, 0.145 + y * reach * 1.08, -0.018 + z * reach, rng.uniform(0.030, 0.046)))
    return np.array(curls)


CURLS = make_curls()


def lift_at(beat):
    """How far gravity has let go (0 to 1)."""
    return ramp(beat, 11.8, 14.9)


def cup_at(beat):
    lift = lift_at(beat)
    return np.array([0.44, 0.05 + lift * (0.25 + 0.015 * math.sin(beat * 2)), -0.33 - 0.17 * lift])


def cat(p, beat):
    """Asleep on the desk; it floats up without giving up its loaf."""
    lift, awe = lift_at(beat), ramp(beat, 12.4, 13.8)
    q = (p - [0.60, 0.15 * lift + 0.01 * math.sin(beat * 1.7) * lift, 0.10]) / 1.25
    far = np.linalg.norm(q - [0, 0.08, 0], axis=1) - 0.30
    near = np.flatnonzero(far < 0.04)
    if not len(near):
        return far * 1.25
    c = q[near]
    breath = 0.003 * math.sin(beat * math.pi / 2)
    body = blend(capsule(c, (0, 0.062, 0.09), (0, 0.064, -0.02), 0.060 + breath),
                 capsule(c, (0, 0.05, 0.10), (0, 0.05, 0.11), 0.055), 0.03)
    head = np.array([0.01, 0.088 + 0.055 * awe, -0.095 + 0.01 * awe])
    shape = blend(body, capsule(c, head, head + [0, -0.004, -0.014], 0.042), 0.025)
    for side in (-1, 1):
        ear = head + [side * 0.026, 0.036, 0.004]
        shape = np.minimum(shape, capsule(c, ear, ear + [side * 0.006, 0.030, 0.004], 0.011))
        paw = (side * 0.03, 0.016, -0.10)
        shape = np.minimum(shape, capsule(c, (side * 0.03, 0.018, -0.04), paw, 0.016))
    joint, heading = np.array([0, 0.045, 0.145]), 0.3
    for i in range(5):  # the tail keeps its own slow time
        heading += 0.34 + 0.24 * math.sin(beat * math.pi / 2 - i * 0.8)
        tip = joint + 0.042 * np.array([0.25, math.sin(heading), math.cos(heading)])
        shape = blend(shape, capsule(c, joint, tip, 0.015 - i * 0.0012), 0.008)
        joint = tip
    far[near] = shape
    return far * 1.25


def scene(p, beat):
    """Distance to every object: (person, headphones, furniture, monitor, hair, cat and cup)."""
    pulse = pulse_at(beat)
    awe = ramp(beat, 12.6, 14.6)  # the typing stops, the head lifts
    sway = 0.012 * math.sin(beat * math.pi / 2)

    # Head, turned about the neck: nods on the beat, then looks up.
    neck = np.array([sway, 0.40, -0.70])
    pitch = 0.20 * pulse * (1 - awe) + 0.10 - 0.55 * awe
    q = p - neck
    cp, sp = math.cos(pitch), math.sin(pitch)
    h = np.stack([q[:, 0], cp * q[:, 1] + sp * q[:, 2], -sp * q[:, 1] + cp * q[:, 2]], 1)
    skull = blend(capsule(h, (0, 0.125, -0.005), (0, 0.155, 0.01), 0.098),
                  capsule(h, (0, 0.065, 0.045), (0, 0.075, 0.05), 0.058), 0.04)
    head = blend(skull, capsule(h, (0, 0.098, 0.105), (0, 0.085, 0.122), 0.012), 0.02)
    # Curls lag a little behind the nod, so they bounce.
    spring = 0.010 * pulse_at(max(0, beat - 0.12)) * (1 - awe)
    hair = np.linalg.norm(h - [0, 0.13, -0.02], axis=1) - 0.28  # cheap bound when far away
    close = np.flatnonzero(hair < 0.03)
    if len(close):
        loose = lift_at(beat)
        centres = (CURLS[:, :3] - [0, 0.13, 0]) * (1 + 0.16 * loose) + [0, 0.13 - spring + 0.014 * loose, 0]
        gaps = np.linalg.norm(h[close, None] - centres[None], axis=2) - CURLS[:, 3]
        hair[close] = gaps.min(1)
    cups = np.minimum(capsule(h, (0.115, 0.11, 0), (0.145, 0.11, 0), 0.045),
                      capsule(h, (-0.115, 0.11, 0), (-0.145, 0.11, 0), 0.045))
    arch = np.hypot(np.hypot(h[:, 0], h[:, 1] - 0.125) - 0.190, h[:, 2]) - 0.014
    arch = np.maximum(arch, 0.11 - h[:, 1])
    phones = np.minimum(cups, arch)

    chest = blend(capsule(p, (-0.15, 0.27, -0.74), (0.15, 0.27, -0.74), 0.085),
                  capsule(p, (0, 0.16, -0.76), (0, -0.18, -0.80), 0.145), 0.12)
    body = blend(chest, capsule(p, (0, 0.28, -0.73), neck + [0, 0.05, 0.01], 0.05), 0.05)
    for side in (-1, 1):
        tap = 0.030 * max(0, math.sin(beat * math.tau * 2 + side * 1.57)) * (1 - awe)
        drift = 0.03 * math.sin(beat * math.pi + side)
        elbow = (side * 0.27, 0.05, -0.60)
        hand = (side * 0.11 + drift * (1 - awe), 0.055 + tap, -0.31)
        arm = blend(capsule(p, (side * 0.20, 0.26, -0.73), elbow, 0.055),
                    capsule(p, elbow, hand, 0.038), 0.03)
        body = blend(body, arm, 0.04)
        knee = (side * 0.12, -0.27, -0.36)
        leg = blend(capsule(p, (side * 0.09, -0.27, -0.78), knee, 0.075),
                    capsule(p, knee, (side * 0.13, -0.70, -0.42), 0.05), 0.04)
        foot = capsule(p, (side * 0.13, -0.71, -0.42), (side * 0.14, -0.71, -0.30), 0.04)
        body = np.minimum(body, np.minimum(leg, foot))
    person = blend(body, head, 0.02)

    things = [box(p, (0.05, -0.03, 0.02), (0.78, 0.022, 0.42)),
              box(p, (0, 0.005, -0.27), (0.21, 0.014, 0.065)),
              disc(p, (0, -0.36, -0.80), 0.20, 0.025),
              capsule(p, (0, -0.38, -0.80), (0, -0.74, -0.80), 0.025),
              disc(p, (0, -0.78, -0.30), 1.12, 0.025)]
    loose = [cat(p, beat), disc(p, cup_at(beat), 0.038, 0.05)]
    for x in (-0.68, 0.78):
        things += [capsule(p, (x, -0.05, z), (x, -0.75, z), 0.018) for z in (-0.34, 0.38)]
    monitor = np.minimum(box(p, (0, 0.38, 0.16), (0.385, 0.295, 0.155), 0.03),
                         box(p, (0, 0.04, 0.17), (0.16, 0.05, 0.12)))
    return np.stack([person, phones, np.minimum.reduce(things), monitor, hair, np.minimum.reduce(loose)], 1)


def maker_light(beat, pulse):
    """Brightness of the desk scene, plus where it is solid, screen or hair."""
    empty = np.zeros((ROWS, COLS))
    show = 1 - ramp(beat, 15.1, 16.9)
    if beat <= 8 or show <= 0:
        return empty, empty, empty, empty
    eye, basis, cx, cy = camera(beat)
    xs = ((np.arange(COLS * 2) + 0.5) * CELL_W / 2 - cx) / FOCAL
    ys = ((np.arange(ROWS * 2) + 0.5) * CELL_H / 2 - cy) / FOCAL
    px, py = np.meshgrid(xs, -ys)
    rays = np.stack([px, py, np.ones_like(px)], -1).reshape(-1, 3) @ basis
    rays /= np.linalg.norm(rays, axis=1, keepdims=True)

    travel = np.full(len(rays), 0.02)
    hit = np.zeros(len(rays), bool)
    live = np.arange(len(rays))
    for _ in range(64):
        gap = scene(eye + rays[live] * travel[live, None], beat).min(1)
        hit[live[gap < 0.003]] = True
        travel[live] += gap * 0.92
        live = live[(gap >= 0.003) & (travel[live] < 5)]
        if not len(live):
            break

    light, screen, hair = np.zeros((3, len(rays)))
    found = np.flatnonzero(hit)
    if len(found):
        p = eye + rays[found] * travel[found, None]
        kind = scene(p, beat).argmin(1)
        normal = np.zeros_like(p)
        for k in np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]]):
            normal += k * scene(p + k * 0.002, beat).min(1)[:, None]
        normal /= np.linalg.norm(normal, axis=1, keepdims=True) + 1e-9

        def lamp(position, reach):
            to = np.asarray(position) - p
            far = np.linalg.norm(to, axis=1)
            return np.clip((normal * to).sum(1) / far, 0, 1) / (1 + (far / reach) ** 2), to, far

        glow, to, far = lamp((0, 0.36, -0.06), 0.62)
        glow *= np.clip(to[:, 2] / far * 1.6 + 0.25, 0, 1)  # the screen only shines forwards
        above, _, _ = lamp((0.5, 1.5, 0.25), 1.7)
        edge = (1 - np.clip(-(normal * rays[found]).sum(1), 0, 1)) ** 2
        tone = np.array([0.85, 1.0, 0.26, 0.24, 0.75, 0.8])[kind]
        fill = np.array([0.20, 0.85, 0.05, 0.04, 0.30, 0.34])[kind]  # the person always reads first
        rim = np.array([0.75, 0.3, 0.30, 0.42, 0.85, 0.75])[kind]
        made = ramp(beat, 11.5, 15)
        value = fill + rim * edge + tone * ((1.35 + 0.45 * pulse) * glow
                                            + made * (0.55 + 0.25 * pulse) * above)
        value *= np.where(p[:, 1] < -0.74, 0.3, 1)
        crown = np.linalg.norm(p - [0, 0.53, -0.71], axis=1)
        groove = np.clip((crown - 0.125) / 0.065, 0.15, 1.35)  # dark between the curls
        value = np.where(kind == 4, value * groove, value)
        face = ((kind == 3) & (normal[:, 2] < -0.9) & (np.abs(p[:, 0]) < SCREEN_HALF[0])
                & (np.abs(p[:, 1] - SCREEN[1]) < SCREEN_HALF[1]))
        value[face] = (0.13 + 0.07 * pulse) * ramp(beat, 8.2, 9.6)
        light[found], screen[found], hair[found] = value, face, kind == 4

    def cells(a):
        return a.reshape(ROWS, 2, COLS, 2).mean((1, 3))

    return np.clip(cells(light), 0, 1) * show, cells(hit.astype(float)) * show, cells(screen), cells(hair)


def screen_picture(beat, pulse):
    """What is on the monitor: the command, then the song as moving levels."""
    image = Image.new("L", TEXTURE)
    draw = ImageDraw.Draw(image)
    typed = COMMAND[:max(0, int((beat - 7.0) / 1.0 * len(COMMAND) + 1))]
    show = ramp(beat, 6.6, 7.1)
    type_text(draw, 72, 376, PROMPT + typed, 215 * show)
    x = 72 + 12 * len(PROMPT + typed)
    draw.rectangle((x, 379, x + 11, 398), fill=round(255 * show))
    on = ramp(beat, 8.3, 9.3)
    for i in range(20):
        wave = 0.5 + 0.5 * math.sin(i * 1.7 + 2 * math.sin(i * 0.6) + beat * math.pi / 2)
        height = round(9 * on * (0.25 + 0.75 * wave) * (0.45 + 0.55 * pulse))
        for j in range(height):
            draw.rectangle((72 + i * 46, 690 - j * 30, 72 + i * 46 + 33, 710 - j * 30), fill=235 - j * 10)
    for i in range(6):  # lines of work, written one after another
        length = (11 + (i * 7) % 17) * 18 * ramp(beat, 8.8 + i * 0.5, 9.4 + i * 0.5)
        if length > 1:
            draw.rectangle((72, 70 + i * 44, 72 + length, 86 + i * 44), fill=170)
    return image


def screen_layer(beat, pulse):
    """The monitor's picture, laid onto the glass in perspective."""
    picture = screen_picture(beat, pulse)
    half_w, half_h = SCREEN_HALF
    corners = [project(beat, SCREEN + [sx * half_w, sy * half_h, 0])
               for sx, sy in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
    width = math.dist(corners[0], corners[1])
    scale = 1
    while width < TEXTURE[0] * scale * 0.6 and scale > 0.25:
        scale /= 2  # shrink first, so the far screen does not shimmer
    picture = picture.resize((int(TEXTURE[0] * scale), int(TEXTURE[1] * scale)), Image.BOX)
    w, h = picture.size
    rows, target = [], []
    for (x, y), (u, v) in zip(corners, ((0, 0), (w, 0), (w, h), (0, h))):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        target += [u, v]
    warp = np.linalg.solve(np.array(rows, float), np.array(target, float))
    flat = picture.transform((WIDTH, HEIGHT), Image.PERSPECTIVE, tuple(warp), Image.BILINEAR)
    return np.asarray(flat, dtype=float)


# ---------------------------------------------------------------- drawing

@lru_cache
def font(size):
    for name in ("/System/Library/Fonts/Menlo.ttc", "DejaVuSansMono.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    sys.exit("No monospace font found: install DejaVu Sans Mono.")


@lru_cache
def tiles(chars):
    """Each character of a ramp, drawn once as a small bitmap."""
    result = []
    for char in chars:
        tile = Image.new("L", (CELL_W, CELL_H))
        ImageDraw.Draw(tile).text((0, 0), char, font=font(13), fill=255)
        result.append(np.asarray(tile, dtype=float) / 255)
    return np.array(result)


def as_ascii(light, chars):
    index = np.clip((light ** 0.8 * len(chars)).astype(int), 0, len(chars) - 1)
    level = np.where(index > 0, 52 + 203 * light ** 0.75, 0)
    picture = tiles(chars)[index] * level[:, :, None, None]
    return picture.transpose(0, 2, 1, 3).reshape(HEIGHT, WIDTH)


def type_text(draw, x, y, text, level, size=20, step=12):
    if level >= 16:
        for i, char in enumerate(text):
            draw.text((x + i * step, y), char, font=font(size), fill=round(min(255, level)))


def draw_stars(draw, beat):
    """A deep field the camera really moves through; it streaks at speed."""
    def depth_moved(b):
        return b / BEATS * 0.25 + 0.75 * ramp(b, 3.2, 8)

    moved, before = depth_moved(beat), depth_moved(beat - 0.10) if beat >= 0.1 else -0.00125
    calm = 1 - ramp(beat, 6.6, 8) + 0.7 * ramp(beat, 9, 11) + 0.3 * ramp(beat, 15.5, 17)
    for x, y, z, phase in STARS:
        near = (z - moved) % 1
        depth = 0.25 + 9 * near
        fade = min(1, near * 6) * min(1, (1 - near) * 5)
        sx, sy = 520 + x * 420 / depth, 250 + y * 420 / depth
        if not (0 <= sx < WIDTH and 0 <= sy < HEIGHT):
            continue
        level = fade * (75 + 90 * phase + 50 * pulse_at(beat) * (phase > 0.5))
        level *= calm
        old = depth + 9 * (moved - before)
        ox, oy = 520 + x * 420 / old, 250 + y * 420 / old
        if math.hypot(sx - ox, sy - oy) > 5 and level > 20:
            draw.line((ox, oy, sx, sy), fill=round(level), width=2)
        elif level > 20:
            draw.rectangle((round(sx), round(sy), round(sx) + 1, round(sy) + 1), fill=round(level))


def draw_steam(draw, beat):
    """Steam from the cup on the desk."""
    x, y = project(beat, cup_at(beat) + [0, 0.07, 0])
    show = ramp(beat, 11, 12.5) * (1 - ramp(beat, 15, 16))
    for i in range(6):
        t = (i / 6 + beat / 4) % 1
        level = 150 * show * math.sin(math.pi * t)
        if level > 16:
            draw.text((x - 4 + 7 * t * math.sin(t * 7 + beat), y - 14 - 46 * t),
                      "~", font=font(13), fill=round(level))


def draw_threads(draw, beat):
    """Typed characters leave the screen, circle the ring and are woven into it."""
    if not 10 < beat < 17:
        return
    distance, cx, cy, _, _ = ring_pose(beat)
    edge = FOCAL / distance
    for launch, u, v, angle, char in THREADS:
        age = (beat - launch) / 1.9
        if not 0 < age < 1:
            continue
        sx, sy = project(beat, SCREEN + [u, v, -0.02])
        start, first = math.hypot(sx - cx, sy - cy), math.atan2(sy - cy, sx - cx)

        def place(a):
            pull = ramp(a, 0, 0.85)
            swing = first - (1.1 + 0.55 * angle) * ramp(a, 0, 1.15)
            reach = mix(start, edge, pull)
            return cx + reach * math.cos(swing), cy + reach * math.sin(swing) * mix(1, 0.9, pull)

        level = 255 * ramp(age, 0, 0.18) * (1 - ramp(age, 0.72, 1))
        for ghost in (3, 2, 1):
            shade = level * 0.42 / ghost
            if shade > 16 and age > 0.03 * ghost:
                x, y = place(age - 0.022 * ghost)
                draw.text((x - 4, y - 8), ".", font=font(13), fill=round(shade))
        if level > 16:
            x, y = place(age)
            draw.text((x - 5, y - 9), char, font=font(16 if age < 0.45 else 13), fill=round(level))


def name_level(x, y, beat):
    """Bright silver, with one slow gleam that crosses the finished name."""
    t = (beat + BEATS if beat < 3 else beat) - 18.5
    gleam = mix(-220, 1180, ramp(t, 0, 2.6))
    return 200 + 55 * math.exp(-((x + (NAME_Y - y) * 0.6 - gleam) / 85) ** 2)


def draw_name(draw, beat):
    for x, y, delay, angle, radius in SPARKS:
        late = delay * 0.9 + (x - NAME_X) / 800 * 0.5
        if beat < 9:  # drawn into the ring, ahead of the camera
            away = ramp(beat, 2.8 + late * 0.7, 4.6 + late * 0.7)
            pose = ring_pose(beat)
        else:
            away = 1 - ramp(beat, 15 + late, 17 + late)
            pose = ring_pose(beat)
        if away <= 0:
            draw.rectangle((x, y, x + TILE_W - 1, y + TILE_H - 1), fill=round(name_level(x, y, beat)))
            continue
        if away >= 1:
            continue

        def place(a):
            if beat < 9:
                orbit, size = angle * 0.15 + 3.4 * a + 2.4, 150 * (1 - a) ** 0.6
            else:
                orbit, size = angle + 2.2 * (1 - a), 178 * radius
            tx = pose[1] + size * math.cos(orbit)
            ty = pose[2] + size * math.sin(orbit) * 0.8
            return mix(x, tx, a), mix(y, ty, a) + 46 * math.sin(math.pi * a) * (radius - 0.9)

        glow = 255 * (1 - away) ** 0.5 if beat < 9 else 255 * min(1, 2.2 * (1 - away)) * (1 - 0.35 * away)
        speed = math.sin(math.pi * away)
        for ghost in (2, 1):  # motion trail
            gx, gy = place(min(1, away + (0.05 if beat > 9 else -0.05) * ghost * speed))
            shade = glow * speed * 0.34 / ghost
            if shade > 16:
                draw.text((gx, gy - 2), ".", font=font(13), fill=round(shade))
        px, py = place(away)
        if away < 0.12:
            settle = mix(name_level(x, y, beat), glow, away / 0.12)
            draw.rectangle((px, py, px + TILE_W - 1, py + TILE_H - 1), fill=round(settle))
        elif glow > 16:
            draw.text((px, py - 2), "@#*+:."[min(5, int(away * 6))], font=font(13), fill=round(glow))


def draw_words(draw, beat, pulse):
    for i, (x, y, level, text) in enumerate(CARD):
        if beat < 10:
            card = 1 - ramp(beat, 2.5 + i * 0.1, 3.6 + i * 0.1)
        else:
            card = ramp(beat, 17.3 + i * 0.15, 18.6 + i * 0.15)
        type_text(draw, x, y, text, level * card)

    for i, (start, text) in enumerate(BOOT):
        show = ramp(beat, start, start + 0.35) * (1 - ramp(beat, 15 + i * 0.15, 16 + i * 0.15))
        flash = math.exp(-2.2 * max(0, beat - start - 0.3))
        type_text(draw, 24, 24 + i * 24, "[ OK ] " + text, (150 + 105 * flash) * show)

    blink = ramp(beat % 1, 0, 0.12) * (1 - ramp(beat % 1, 0.5, 0.72))
    if beat < 2.9 or beat > 19:
        draw.rectangle((216, 599, 227, 618), fill=round(255 * blink))


def draw_frame(frame):
    beat = frame / FRAMES_PER_BEAT
    pulse = pulse_at(beat)
    sky = ring_light(beat, pulse)
    desk, solid, glass, hair = maker_light(beat, pulse)

    back = Image.new("L", (WIDTH, HEIGHT))
    draw_stars(ImageDraw.Draw(back), beat)
    stars = np.asarray(back, dtype=float)

    def pixels(cells):
        return np.kron(cells, np.ones((CELL_H, CELL_W)))

    stars = stars * pixels(np.clip(1 - sky * 7 - solid * 3, 0, 1))
    curls = hair > 0.5
    layers = [as_ascii(np.where(curls, 0, np.maximum(sky, desk)), SOLID),
              as_ascii(np.where(curls, desk, 0), CURLY), stars]
    if 6.6 < beat < 17:
        seen = pixels((glass > 0.3).astype(float)) if beat > 8 else 1
        layers.append(screen_layer(beat, pulse) * seen * (1 - ramp(beat, 15.1, 16.9)))
    picture = np.maximum.reduce(layers)

    image = Image.fromarray(np.clip(picture, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    draw_steam(draw, beat)
    draw_threads(draw, beat)
    draw_name(draw, beat)
    draw_words(draw, beat, pulse)
    return image.point([round(v * (GRAYS - 1) / 255) for v in range(256)]).tobytes()


def still():
    light = ring_light(0, 0)
    light[light < 0.18] = 0
    index = np.clip((light ** 0.8 * len(SOLID)).astype(int), 0, len(SOLID) - 1)
    lines = ["".join(SOLID[i] for i in row).rstrip() for row in index]
    lines = [line for line in lines if line]
    margin = min(len(line) - len(line.lstrip()) for line in lines)
    print("\n".join(line[margin:] for line in lines))


def main():
    if "--still" in sys.argv:
        return still()
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        raw = list(pool.map(draw_frame, range(FRAMES), chunksize=8))
    palette = [round(mix(a, b, i / (GRAYS - 1))) for i in range(GRAYS) for a, b in zip(BG, FG)]
    frames = []
    for data in raw:
        image = Image.frombytes("P", (WIDTH, HEIGHT), data)
        image.putpalette(palette)
        frames.append(image)
    OUTPUT.parent.mkdir(exist_ok=True)
    frames = [frame.convert("RGB") for frame in frames]
    frames[0].save(OUTPUT, save_all=True, append_images=frames[1:],
                   duration=FRAME_MS, loop=0, lossless=True, quality=50, method=3)
    print(f"[ OK ] {OUTPUT.name}: {FRAMES} frames, {OUTPUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
