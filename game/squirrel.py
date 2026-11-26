"""Cartoon squirrel: procedurally drawn sprites plus the pop-up / run behaviour.

The squirrel art is original and drawn in code (no image files needed). If a
file assets/squirrel_peek.png or assets/squirrel_run.png exists (white
silhouette on transparent, facing right), it is used instead and tinted to the
theme colour.
"""

import math
import random
from pathlib import Path

import pygame

from .glow import blur, lighten, scale_color

ASSETS = Path(__file__).resolve().parent.parent / "assets"


# ---------------------------------------------------------------- shapes --
# Designed in a 100 x 100 box, facing right. Each entry: (kind, params...)

PEEK_BODY = [
    ("ellipse", 36, 44, 32, 48),         # body
    ("circle", 56, 32, 14),              # head
    ("poly", (48, 22), (50, 7), (57, 19)),   # back ear
    ("poly", (58, 19), (64, 6), (67, 22)),   # front ear
    ("circle", 68, 36, 7),               # snout
    ("ellipse", 58, 55, 13, 9),          # front paws
    ("ellipse", 42, 86, 30, 8),          # feet
]
PEEK_TAIL = [("circle", x, y, r) for x, y, r in
             [(38, 86, 10), (30, 79, 12), (24, 67, 13), (21, 53, 13), (23, 39, 12), (29, 28, 10), (37, 22, 8)]]
PEEK_EYE = (61, 29, 3)

RUN_BODY = [
    ("ellipse", 34, 48, 42, 24),
    ("circle", 78, 50, 12),
    ("poly", (71, 41), (74, 28), (80, 39)),
    ("poly", (79, 40), (85, 29), (87, 43)),
    ("circle", 89, 53, 6),
    ("ellipse", 30, 64, 16, 10),          # back leg
    ("ellipse", 64, 66, 15, 9),           # front leg
]
RUN_TAIL = [("circle", x, y, r) for x, y, r in
            [(37, 56, 9), (29, 48, 11), (21, 40, 12), (15, 30, 11), (15, 20, 9), (21, 13, 7)]]
RUN_EYE = (82, 47, 2.5)


def _draw_shapes(surf, shapes, k, pad, color=(255, 255, 255)):
    for kind, *p in shapes:
        if kind == "circle":
            x, y, r = p
            pygame.draw.circle(surf, color, (pad + x * k, pad + y * k), r * k)
        elif kind == "ellipse":
            x, y, w, h = p
            pygame.draw.ellipse(surf, color, pygame.Rect(pad + x * k, pad + y * k, w * k, h * k))
        elif kind == "poly":
            pygame.draw.polygon(surf, color, [(pad + x * k, pad + y * k) for x, y in p])


def _outline(mask_surf):
    mask = pygame.mask.from_surface(mask_surf)
    pts = mask.outline(2)
    return pts if len(pts) > 2 else None


def _render_pose(body, tail, eye, size, color, image_path):
    """Return (surface, content_top, content_bottom) for one right-facing pose."""
    k = size / 100.0
    pad = max(6, size // 6)
    dim = size + 2 * pad

    silhouette = pygame.Surface((dim, dim), pygame.SRCALPHA)
    tail_only = pygame.Surface((dim, dim), pygame.SRCALPHA)
    custom = None
    if image_path is not None and image_path.exists():
        try:
            custom = pygame.image.load(str(image_path)).convert_alpha()
        except pygame.error:
            custom = None
    if custom is not None:
        custom = pygame.transform.smoothscale(custom, (size, size))
        silhouette.blit(custom, (pad, pad))
    else:
        _draw_shapes(silhouette, tail + body, k, pad)
        _draw_shapes(tail_only, tail, k, pad)

    out = pygame.Surface((dim, dim), pygame.SRCALPHA)
    rim = lighten(color, 0.5)
    outline = _outline(silhouette)

    # Glow around the outline.
    if outline:
        glow = pygame.Surface((dim, dim), pygame.SRCALPHA)
        pygame.draw.lines(glow, (*color, 255), True, outline, max(4, size // 14))
        glow = blur(glow, 5)
        out.blit(glow, (0, 0))
        out.blit(glow, (0, 0))

    # Dim body fill so the squirrel reads as a solid shape and hides rings behind it.
    fill = silhouette.copy()
    fill.fill((*scale_color(color, 0.55), 255), special_flags=pygame.BLEND_RGBA_MULT)
    out.blit(fill, (0, 0))

    if custom is None:
        # Tail a bit brighter, with its own inner edge, so it separates from the body.
        tail_fill = tail_only.copy()
        tail_fill.fill((*scale_color(color, 0.75), 255), special_flags=pygame.BLEND_RGBA_MULT)
        out.blit(tail_fill, (0, 0))
        tail_line = _outline(tail_only)
        if tail_line:
            pygame.draw.lines(out, scale_color(rim, 0.6), True, tail_line, max(1, size // 50))

    if outline:
        pygame.draw.lines(out, rim, True, outline, max(2, size // 35))

    if custom is None and eye:
        ex, ey, er = eye
        centre = (pad + ex * k, pad + ey * k)
        pygame.draw.circle(out, (0, 0, 0, 255), centre, er * k + 1)
        pygame.draw.circle(out, (255, 255, 255, 255), (centre[0] + er * k * 0.35, centre[1] - er * k * 0.35), max(1, er * k * 0.35))

    bounds = silhouette.get_bounding_rect()
    return out, bounds.top, bounds.bottom


class SquirrelSprites:
    """All poses for one theme colour and size, facing both ways."""

    def __init__(self, color, size):
        self.poses = {}
        for name, (body, tail, eye) in {"peek": (PEEK_BODY, PEEK_TAIL, PEEK_EYE),
                                        "run": (RUN_BODY, RUN_TAIL, RUN_EYE)}.items():
            surf, top, bottom = _render_pose(body, tail, eye, size, color, ASSETS / f"squirrel_{name}.png")
            self.poses[(name, 1)] = (surf, top, bottom)
            self.poses[(name, -1)] = (pygame.transform.flip(surf, True, False), top, bottom)

    def get(self, pose, facing):
        return self.poses[(pose, facing)]


# -------------------------------------------------------------- behaviour --

HIDDEN, RISING, PEEKING, SINKING, RUNNING = range(5)


class Squirrel:
    def __init__(self, rng=random):
        self.rng = rng
        self.state = HIDDEN
        self.timer = rng.uniform(0.3, 1.5)
        self.hole = None
        self.target = None
        self.pos = (0.0, 0.0)
        self.facing = 1
        self.rise = 0.0          # 0 = fully inside the hole, 1 = fully out
        self.look_timer = 0.0
        self.age = 0.0

    def release(self):
        for h in (self.hole, self.target):
            if h is not None:
                h.occupied = False
        self.hole = self.target = None

    def reset(self):
        self.release()
        self.state = HIDDEN
        self.timer = self.rng.uniform(0.3, 1.5)

    def update(self, dt, holes, params):
        self.age += dt
        self.timer -= dt
        if self.state == HIDDEN:
            if self.timer <= 0:
                free = [h for h in holes if not h.occupied]
                if free:
                    self.hole = self.rng.choice(free)
                    self.hole.occupied = True
                    self.pos = self.hole.emerge_point
                    self.facing = self.rng.choice((-1, 1))
                    self.state, self.rise = RISING, 0.0
                else:
                    self.timer = 0.5
        elif self.state == RISING:
            self.rise = min(1.0, self.rise + dt / params["rise"])
            if self.rise >= 1.0:
                self._start_peek(params)
        elif self.state == PEEKING:
            self.look_timer -= dt
            if self.look_timer <= 0:
                self.facing = -self.facing
                self.look_timer = self.rng.uniform(0.4, 1.0)
            if self.timer <= 0:
                free = [h for h in holes if not h.occupied]
                if free and self.rng.random() < params["run_chance"]:
                    self.target = self.rng.choice(free)
                    self.target.occupied = True
                    self.facing = 1 if self.target.x >= self.hole.x else -1
                    self.state = RUNNING
                else:
                    self.state = SINKING
        elif self.state == SINKING:
            self.rise = max(0.0, self.rise - dt / params["rise"])
            if self.rise <= 0.0:
                self.release()
                self.state = HIDDEN
                self.timer = self.rng.uniform(*params["hidden"])
        elif self.state == RUNNING:
            tx, ty = self.target.emerge_point
            x, y = self.pos
            dist = math.hypot(tx - x, ty - y)
            step = params["run_speed"] * dt
            if dist <= step:
                self.pos = (tx, ty)
                self.hole.occupied = False
                self.hole, self.target = self.target, None
                self._start_peek(params, shorter=True)
            else:
                self.pos = (x + (tx - x) / dist * step, y + (ty - y) / dist * step)

    def _start_peek(self, params, shorter=False):
        self.state = PEEKING
        self.rise = 1.0
        lo, hi = params["peek"]
        self.timer = self.rng.uniform(lo, hi) * (0.7 if shorter else 1.0)
        self.look_timer = self.rng.uniform(0.4, 1.0)

    def draw(self, screen, sprites):
        if self.state == HIDDEN:
            return
        x, y = self.pos
        if self.state == RUNNING:
            surf, top, bottom = sprites.get("run", self.facing)
            hop = abs(math.sin(self.age * 14)) * (bottom - top) * 0.18
            screen.blit(surf, (x - surf.get_width() / 2, y - bottom - hop))
            return
        surf, top, bottom = sprites.get("peek", self.facing)
        rise = self.rise
        if self.state == PEEKING:
            rise = 1.0 + 0.025 * math.sin(self.age * 6)  # gentle breathing bob
        # Place the sprite so its feet sit on the hole line when fully risen, and
        # crop everything below that line so it looks like it climbs out of the hole.
        surf_y = y - bottom + (1.0 - rise) * (bottom - top)
        visible = int(y - surf_y)
        if visible <= 0:
            return
        visible = min(visible, surf.get_height())
        screen.blit(surf, (x - surf.get_width() / 2, surf_y), pygame.Rect(0, 0, surf.get_width(), visible))
