"""Small drawing helpers for the neon look."""

import pygame


def blur(surface, factor):
    """Cheap blur: shrink then enlarge with smoothing. Works on alpha surfaces."""
    w, h = surface.get_size()
    small = pygame.transform.smoothscale(surface, (max(1, w // factor), max(1, h // factor)))
    return pygame.transform.smoothscale(small, (w, h))


def scale_color(color, k):
    return tuple(max(0, min(255, int(c * k))) for c in color[:3])


def lighten(color, amount):
    """Mix a colour towards white; amount 0..1."""
    return tuple(int(c + (255 - c) * amount) for c in color[:3])
