"""PawPilots floor game: glowing holes with squirrels that pop up and run around.

Run from the repo root:  python -m game          (fullscreen on display 0)
                         python -m game --windowed
See README.md for all options and keyboard controls.
"""

import argparse
import os
import random
import sys
import time

import pygame

from . import config
from .glow import scale_color
from .holes import RingRenderer, layout_holes, ring_radius_for
from .squirrel import PEEKING, RISING, SINKING, Squirrel, SquirrelSprites

PLAYING, FINALE, RESTING = "playing", "finale", "resting"


class Game:
    def __init__(self, settings, enforce_cooldown=True):
        self.s = settings
        self.enforce_cooldown = enforce_cooldown
        self.rng = random.Random()
        self.rings = RingRenderer()
        self.area = pygame.Rect(self.s["play_area"])
        self.t = 0.0
        self.paused = False
        self.show_fps = False
        self.show_calibration = False
        self.show_test_pattern = False
        self.hud_until = 4.0
        self.message = ""
        self.font = pygame.font.Font(None, 30)
        self.small_font = pygame.font.Font(None, 24)
        self.big_font = pygame.font.Font(None, 64)
        self.squirrels = []
        self.sprites = None
        self.rebuild()
        self.start_session()

    # ------------------------------------------------------------ setup --
    @property
    def params(self):
        return config.DIFFICULTY[self.s["difficulty"]]

    @property
    def color(self):
        return config.THEMES[self.s["theme"]]

    def rebuild(self):
        """Re-lay holes and sprites after the play area, theme or difficulty changes."""
        for sq in self.squirrels:
            sq.release()
        self.holes = layout_holes(self.area, self.params["holes"], self.rng)
        radius = ring_radius_for(self.area)
        self.sprites = SquirrelSprites(self.color, int(radius * 3.4))
        self.squirrels = [Squirrel(self.rng) for _ in range(self.params["squirrels"])]

    def start_session(self):
        self.state = PLAYING
        self.state_time = 0.0
        for sq in self.squirrels:
            sq.reset()

    def save(self):
        """Persist only what the owner changes in-game; command-line overrides stay temporary."""
        self.s["play_area"] = list(self.area)
        stored = config.load_settings()
        stored.update({k: self.s[k] for k in ("theme", "difficulty", "play_area")})
        config.save_settings(stored)

    def notify(self, text, seconds=2.5):
        self.message = text
        self.hud_until = self.t + seconds

    # ------------------------------------------------------------ input --
    def handle_key(self, event):
        key, mods = event.key, event.mod
        shift = mods & pygame.KMOD_SHIFT
        self.hud_until = self.t + 4.0

        if key == pygame.K_ESCAPE:
            return False
        if key == pygame.K_t:
            i = config.THEME_ORDER.index(self.s["theme"])
            self.s["theme"] = config.THEME_ORDER[(i + 1) % len(config.THEME_ORDER)]
            self.sprites = SquirrelSprites(self.color, int(ring_radius_for(self.area) * 3.4))
            self.save()
            self.notify(f"Theme: {self.s['theme']}")
        elif key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS, pygame.K_MINUS, pygame.K_KP_MINUS):
            step = -1 if key in (pygame.K_MINUS, pygame.K_KP_MINUS) else 1
            new = min(5, max(1, self.s["difficulty"] + step))
            if new != self.s["difficulty"]:
                self.s["difficulty"] = new
                self.rebuild()
                self.save()
            self.notify(f"Difficulty: {self.s['difficulty']}")
        elif key == pygame.K_SPACE:
            self.paused = not self.paused
            self.notify("Paused" if self.paused else "Resumed")
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if self.state == RESTING and self.enforce_cooldown and self.rest_left() > 0:
                self.notify(f"Dog is resting: {fmt(self.rest_left())} left")
            else:
                self.start_session()
                self.notify("New session")
        elif key == pygame.K_r:
            self.rebuild()
            self.notify("Holes shuffled")
        elif key == pygame.K_f:
            self.show_fps = not self.show_fps
        elif key == pygame.K_c:
            self.show_calibration = not self.show_calibration
        elif key == pygame.K_p:
            self.show_test_pattern = not self.show_test_pattern
        elif key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
            self.adjust_area(key, shift)
        return True

    def adjust_area(self, key, resize):
        a = self.area.copy()
        step = 20
        dx = {pygame.K_LEFT: -step, pygame.K_RIGHT: step}.get(key, 0)
        dy = {pygame.K_UP: -step, pygame.K_DOWN: step}.get(key, 0)
        if resize:
            a.inflate_ip(dx * 2, -dy * 2)  # right/up = bigger
            a.w, a.h = max(300, a.w), max(200, a.h)
        else:
            a.move_ip(dx, dy)
        a.clamp_ip(pygame.Rect((0, 0), config.LOGICAL_SIZE))
        a = a.clip(pygame.Rect((0, 0), config.LOGICAL_SIZE))
        self.area = a
        self.show_calibration = True
        self.rebuild()
        self.save()
        self.notify(f"Play area {a.w}x{a.h} at ({a.x},{a.y})")

    # ----------------------------------------------------------- update --
    def rest_left(self):
        return max(0.0, self.s["cooldown_minutes"] * 60 - self.state_time)

    def session_left(self):
        return max(0.0, self.s["session_minutes"] * 60 - self.state_time)

    def update(self, dt):
        self.t += dt
        if self.paused:
            return
        self.state_time += dt
        if self.state == PLAYING:
            for sq in self.squirrels:
                sq.update(dt, self.holes, self.params)
            if self.session_left() <= 0:
                self.state, self.state_time = FINALE, 0.0
                for sq in self.squirrels:
                    sq.release()
        elif self.state == FINALE:
            if self.state_time >= config.FINALE_SECONDS:
                self.state, self.state_time = RESTING, 0.0

    # ------------------------------------------------------------- draw --
    def draw(self, screen, fps):
        screen.fill((0, 0, 0))
        if self.show_test_pattern:
            self.draw_test_pattern(screen)
        elif self.state == PLAYING:
            self.draw_play(screen)
        elif self.state == FINALE:
            self.draw_finale(screen)
        else:
            self.draw_rest(screen)

        if self.show_calibration:
            self.draw_calibration(screen)
        self.draw_hud(screen, fps)

    def draw_play(self, screen):
        # A ring with a squirrel in it is drawn in two halves: back half behind the
        # squirrel, front lip on top, so the squirrel looks like it sits *inside* the hole.
        in_hole = {id(sq.hole) for sq in self.squirrels
                   if sq.state in (RISING, PEEKING, SINKING) and sq.hole is not None}
        fronts = []
        for h in self.holes:
            ring = self.rings.get(h.radius, self.color, h.pulse_level(self.t))
            rect = ring.get_rect(center=(h.x, h.y))
            if id(h) in in_hole:
                half = rect.h // 2
                screen.blit(ring, rect.topleft, pygame.Rect(0, 0, rect.w, half), special_flags=pygame.BLEND_ADD)
                fronts.append((ring, rect, half))
            else:
                screen.blit(ring, rect, special_flags=pygame.BLEND_ADD)
        for sq in sorted(self.squirrels, key=lambda s: s.pos[1]):
            sq.draw(screen, self.sprites)
        for ring, rect, half in fronts:
            screen.blit(ring, (rect.x, rect.y + half), pygame.Rect(0, half, rect.w, rect.h - half),
                        special_flags=pygame.BLEND_ADD)

    def draw_finale(self, screen):
        # Rings flash for a few seconds, then fade out: time to hand over a real toy or treat.
        p = self.state_time / config.FINALE_SECONDS
        on = int(self.state_time * 6) % 2 == 0
        fade = 1.0 if p < 0.6 else max(0.0, (1.0 - p) / 0.4)
        if on or p >= 0.6:
            for h in self.holes:
                ring = self.rings.flash(h.radius, self.color)
                if fade < 1.0:
                    ring = ring.copy()
                    ring.fill(scale_color((255, 255, 255), fade), special_flags=pygame.BLEND_MULT)
                screen.blit(ring, ring.get_rect(center=(h.x, h.y)), special_flags=pygame.BLEND_ADD)
        text = self.big_font.render("Great hunt! Toy or treat time", True, scale_color(self.color, 0.9))
        screen.blit(text, text.get_rect(center=self.area.center))

    def draw_rest(self, screen):
        left = self.rest_left()
        if left > 0:
            msg = f"Resting: next session in {fmt(left)}"
        else:
            msg = "Ready: press Enter to play"
        text = self.small_font.render(msg, True, (70, 70, 70))
        screen.blit(text, (self.area.x + 8, self.area.bottom - 30))

    def draw_calibration(self, screen):
        col = scale_color(self.color, 0.6)
        pygame.draw.rect(screen, col, self.area, 2)
        L = 40
        for cx, cy, sx, sy in [(self.area.left, self.area.top, 1, 1), (self.area.right - 1, self.area.top, -1, 1),
                               (self.area.left, self.area.bottom - 1, 1, -1), (self.area.right - 1, self.area.bottom - 1, -1, -1)]:
            pygame.draw.line(screen, (200, 200, 200), (cx, cy), (cx + L * sx, cy), 4)
            pygame.draw.line(screen, (200, 200, 200), (cx, cy), (cx, cy + L * sy), 4)
        tip = self.small_font.render("Arrows: move area   Shift+Arrows: resize   C: hide", True, (120, 120, 120))
        screen.blit(tip, tip.get_rect(center=(self.area.centerx, self.area.centery)))

    def draw_test_pattern(self, screen):
        """For the projector bench test (M0): grid, brightness swatches and focus text."""
        w, h = config.LOGICAL_SIZE
        for x in range(0, w, 80):
            pygame.draw.line(screen, (60, 60, 60), (x, 0), (x, h))
        for y in range(0, h, 80):
            pygame.draw.line(screen, (60, 60, 60), (0, y), (w, y))
        pygame.draw.rect(screen, (255, 255, 255), (0, 0, w, h), 3)
        sw = 200
        swatches = [("white", (255, 255, 255))] + [(n, config.THEMES[n]) for n in config.THEME_ORDER]
        x0 = (w - len(swatches) * (sw + 30)) // 2
        for i, (name, col) in enumerate(swatches):
            r = pygame.Rect(x0 + i * (sw + 30), 200, sw, sw)
            pygame.draw.rect(screen, col, r)
            label = self.font.render(name, True, col)
            screen.blit(label, label.get_rect(midtop=(r.centerx, r.bottom + 12)))
        pygame.draw.circle(screen, (255, 255, 255), (w // 2, 600), 70, 4)
        for i, size in enumerate((18, 26, 40)):
            t = pygame.font.Font(None, size).render("Focus test  PawPilots", True, (230, 230, 230))
            screen.blit(t, (40, 40 + i * 45))
        tip = self.small_font.render("P: back to game", True, (120, 120, 120))
        screen.blit(tip, (w - 200, h - 40))

    def draw_hud(self, screen, fps):
        lines = []
        if self.t < self.hud_until:
            if self.message:
                lines.append(self.message)
            if self.state == PLAYING:
                lines.append(f"{self.s['theme']}  |  level {self.s['difficulty']}  |  {fmt(self.session_left())} left")
            lines.append("T theme  +/- level  Space pause  Enter new  R shuffle  C area  P test  F fps  Esc quit")
        if self.paused:
            lines.insert(0, "PAUSED")
        if self.show_fps:
            lines.insert(0, f"{fps:.0f} fps")
        for i, line in enumerate(lines):
            surf = self.small_font.render(line, True, (110, 110, 110))
            screen.blit(surf, (12, 10 + i * 24))


def fmt(seconds):
    seconds = int(seconds + 0.999)
    return f"{seconds // 60}:{seconds % 60:02d}"


def parse_args(argv):
    p = argparse.ArgumentParser(description="PawPilots projected floor game for dogs")
    p.add_argument("--windowed", action="store_true", help="run in a window instead of fullscreen")
    p.add_argument("--display", type=int, default=0, help="screen index to use (projector is usually 1 on a laptop)")
    p.add_argument("--list-displays", action="store_true", help="print connected screens and exit")
    p.add_argument("--theme", choices=config.THEME_ORDER)
    p.add_argument("--difficulty", type=int, choices=range(1, 6))
    p.add_argument("--session-minutes", type=float)
    p.add_argument("--cooldown-minutes", type=float)
    p.add_argument("--no-cooldown", action="store_true", help="let Enter start a session during the rest period")
    p.add_argument("--test-pattern", action="store_true", help="start on the projector test pattern")
    p.add_argument("--show-fps", action="store_true")
    p.add_argument("--run-seconds", type=float, help="quit automatically after this many seconds (testing)")
    p.add_argument("--screenshot", help="save the last frame to this PNG file on exit (testing)")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    pygame.init()

    if args.list_displays:
        for i, size in enumerate(pygame.display.get_desktop_sizes()):
            print(f"display {i}: {size[0]}x{size[1]}")
        return 0

    settings = config.load_settings()
    for key in ("theme", "difficulty", "session_minutes", "cooldown_minutes"):
        value = getattr(args, key)
        if value is not None:
            settings[key] = value

    displays = pygame.display.get_num_displays()
    display = args.display if 0 <= args.display < displays else 0
    flags = pygame.SCALED | (pygame.RESIZABLE if args.windowed else pygame.FULLSCREEN)
    screen = pygame.display.set_mode(config.LOGICAL_SIZE, flags, display=display)
    pygame.display.set_caption("PawPilots")
    if not args.windowed:
        pygame.mouse.set_visible(False)

    game = Game(settings, enforce_cooldown=not args.no_cooldown)
    game.show_test_pattern = args.test_pattern
    game.show_fps = args.show_fps

    clock = pygame.time.Clock()
    started = time.monotonic()
    frames = 0
    running = True
    while running:
        dt = min(clock.tick(config.FPS) / 1000.0, 0.1)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                running = game.handle_key(event) and running
        game.update(dt)
        game.draw(screen, clock.get_fps())
        pygame.display.flip()
        frames += 1
        if args.run_seconds is not None and time.monotonic() - started >= args.run_seconds:
            running = False

    elapsed = time.monotonic() - started
    if args.screenshot:
        pygame.image.save(screen, args.screenshot)
    if args.run_seconds is not None:
        print(f"ran {elapsed:.1f}s, {frames} frames, average {frames / max(elapsed, 1e-6):.1f} fps")
    game.save()
    pygame.quit()
    return 0
