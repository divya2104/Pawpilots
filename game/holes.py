"""Glowing rings ("holes") and their layout inside the play area."""

import math
import random

import pygame

from .glow import blur, lighten, scale_color

PULSE_LEVELS = 12


class RingRenderer:
    """Pre-renders ring images (on black, for additive blending) at several brightness levels."""

    def __init__(self):
        self._cache = {}

    def get(self, radius, color, level):
        key = (radius, color, level)
        surf = self._cache.get(key)
        if surf is None:
            brightness = 0.55 + 0.45 * level / (PULSE_LEVELS - 1)
            surf = self._render(radius, color, brightness)
            self._cache[key] = surf
        return surf

    def flash(self, radius, color):
        return self.get(radius, color, PULSE_LEVELS - 1)

    @staticmethod
    def _render(radius, color, brightness):
        pad = int(radius * 0.7)
        size = (radius + pad) * 2
        centre = (size // 2, size // 2)
        surf = pygame.Surface((size, size))

        # Wide soft halo.
        halo = pygame.Surface((size, size))
        pygame.draw.circle(halo, scale_color(color, brightness), centre, radius, width=max(6, radius // 3))
        halo = blur(halo, 8)
        surf.blit(halo, (0, 0), special_flags=pygame.BLEND_ADD)
        surf.blit(halo, (0, 0), special_flags=pygame.BLEND_ADD)

        # Faint inner shading that suggests depth inside the hole.
        inner = pygame.Surface((size, size))
        pygame.draw.circle(inner, scale_color(color, 0.35 * brightness), centre, int(radius * 0.82), width=max(3, radius // 8))
        surf.blit(blur(inner, 4), (0, 0), special_flags=pygame.BLEND_ADD)

        # Crisp bright rim.
        pygame.draw.circle(surf, scale_color(lighten(color, 0.25), brightness), centre, radius, width=max(3, radius // 10))
        return surf


class Hole:
    def __init__(self, x, y, radius):
        self.x = x
        self.y = y
        self.radius = radius
        self.phase = random.uniform(0, math.tau)
        self.occupied = False

    @property
    def emerge_point(self):
        """Where a squirrel's feet sit when it is standing in this hole."""
        return (self.x, self.y + self.radius * 0.3)

    def pulse_level(self, t):
        b = 0.5 + 0.5 * math.sin(t * math.tau * 0.5 + self.phase)
        return int(round(b * (PULSE_LEVELS - 1)))


def ring_radius_for(area):
    return max(18, int(min(area.w, area.h) * 0.075))


def layout_holes(area, count, rng=random):
    """Spread `count` holes over the play area without overlap.

    The top margin is larger so a squirrel standing in a top-row hole still fits.
    """
    r = ring_radius_for(area)
    left, right = area.left + r * 1.6, area.right - r * 1.6
    top, bottom = area.top + r * 3.0, area.bottom - r * 1.6
    if right <= left or bottom <= top:
        return [Hole(area.centerx, area.centery, r)]

    min_dist = r * 3.4
    for _ in range(6):
        holes = []
        for _ in range(3000):
            x, y = rng.uniform(left, right), rng.uniform(top, bottom)
            if all(math.hypot(x - h.x, y - h.y) >= min_dist for h in holes):
                holes.append(Hole(x, y, r))
                if len(holes) == count:
                    return holes
        min_dist *= 0.85  # Area too small for this many holes: pack tighter.
    return holes
