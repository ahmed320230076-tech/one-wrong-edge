"""Test data with a known truth: rolled and curved sheets, and pictures of a small house.

Every shape is a function (n, noise, rng) -> Shape. The truth belongs to the points before
the noise. rng is a numpy RandomState or Generator.
"""

from dataclasses import dataclass

import numpy as np
from scipy.spatial.distance import pdist, squareform


@dataclass(frozen=True)
class Shape:
    points: np.ndarray  # (n, d)
    color: np.ndarray  # (n,), only for drawing
    flat: np.ndarray | None = None  # (n, 2): where each point lies on the unrolled sheet
    ways: np.ndarray | None = None  # (n, n): true shortest ways on the surface
    hidden: np.ndarray | None = None  # what made the data, if it is not a sheet


def _noisy(points, noise, rng):
    return points + noise * rng.standard_normal(size=points.shape[::-1]).T


def spiral_length(t):
    """Length of the spiral (t cos t, t sin t) from 0 to t."""
    return (t * np.sqrt(1 + t * t) + np.arcsinh(t)) / 2


def _draw_roll(n, rng):
    # The same draws in the same order as scikit-learn's make_swiss_roll.
    t = 1.5 * np.pi * (1 + 2 * rng.uniform(size=n))
    height = 21 * rng.uniform(size=n)
    return t, height


def _rolled(t, height):
    return np.column_stack([t * np.cos(t), height, t * np.sin(t)])


def roll(n, noise, rng):
    """The Swiss roll."""
    t, height = _draw_roll(n, rng)
    flat = np.column_stack([spiral_length(t), height])
    ways = squareform(pdist(flat))
    return Shape(_noisy(_rolled(t, height), noise, rng), t, flat, ways)


def s_curve(n, noise, rng):
    """A sheet bent like the letter S: two arcs of radius 5."""
    a = 3 * np.pi * (rng.uniform(size=n) - 0.5)
    v = rng.uniform(size=n)
    points = 5 * np.column_stack([np.sin(a), 2 * v, np.sign(a) * (np.cos(a) - 1)])
    flat = np.column_stack([5 * a, 10 * v])
    return Shape(_noisy(points, noise, rng), a, flat, squareform(pdist(flat)))


def bowl(n, noise, rng, radius=10):
    """Half of a ball. No flat map keeps its distances."""
    # On a ball, equal steps in height have equal area: a uniform height covers it evenly.
    up = rng.uniform(size=n)
    angle = 2 * np.pi * rng.uniform(size=n)
    side = np.sqrt(1 - up**2)
    unit = np.column_stack([side * np.cos(angle), side * np.sin(angle), up])
    ways = radius * np.arccos(np.clip(unit @ unit.T, -1, 1))
    np.fill_diagonal(ways, 0)  # rounding leaves tiny ways from a point to itself
    return Shape(_noisy(radius * unit, noise, rng), up, ways=ways)


def tube(n, noise, rng, radius=5, height=20):
    """An open tube. It cannot be laid flat without cutting it."""
    angle = 2 * np.pi * rng.uniform(size=n)
    z = height * rng.uniform(size=n)
    points = np.column_stack([radius * np.cos(angle), radius * np.sin(angle), z])
    turn = np.abs(angle[:, None] - angle[None])
    turn = np.minimum(turn, 2 * np.pi - turn)  # the shorter way round
    ways = np.hypot(radius * turn, z[:, None] - z[None])
    return Shape(_noisy(points, noise, rng), z, ways=ways)


def hole_of_window():
    """The rectangle missing from the window sheet: the middle third of length and height."""
    start, end = spiral_length(1.5 * np.pi), spiral_length(4.5 * np.pi)
    third = (end - start) / 3
    return np.array([start + third, 7.0]), np.array([start + 2 * third, 14.0])


def _crosses(p, q, low, high):
    """Does the straight line from p to q pass through the inside of the rectangle?"""
    p, q = np.broadcast_arrays(p, q)
    step = q - p
    with np.errstate(divide="ignore", invalid="ignore"):
        a, b = (low - p) / step, (high - p) / step
    # a and b: the share of the way after which the line reaches the two sides of the hole,
    # once for the length and once for the height. It is between them from "enter" to "leave".
    enter, leave = np.minimum(a, b), np.maximum(a, b)
    # A line that does not move in one direction is between those sides always or never.
    still, always = step == 0, (p > low) & (p < high)
    enter = np.where(still, np.where(always, -np.inf, np.inf), enter)
    leave = np.where(still, np.where(always, np.inf, -np.inf), leave)
    # Inside the hole means between the sides both ways at once, on the line itself (0 to 1).
    first = np.maximum(enter.max(axis=-1), 0)
    last = np.minimum(leave.min(axis=-1), 1)
    return last - first > 1e-12  # touching a corner is not crossing


def ways_around(flat, low, high):
    """Shortest ways on a flat sheet with a rectangular hole."""
    corners = np.array([low, [high[0], low[1]], high, [low[0], high[1]]])

    def straight(p, q):
        length = np.linalg.norm(p - q, axis=-1)
        return np.where(_crosses(p, q, low, high), np.inf, length)

    # A shortest way is straight, or it bends only at corners of the hole.
    between = straight(corners[:, None], corners[None])  # (4, 4): along the sides
    between = np.min(between[:, :, None] + between[None], axis=1)  # the far corner: two sides
    to_corner = straight(flat[:, None], corners[None])  # (n, 4): only corners in sight
    to_last_corner = np.min(to_corner[:, :, None] + between[None], axis=1)  # (n, 4)
    bent = np.min([to_last_corner[:, c, None] + to_corner[:, c] for c in range(4)], axis=0)
    ways = np.minimum(straight(flat[:, None], flat[None]), bent)
    return np.minimum(ways, ways.T)


def window(n, noise, rng):
    """The roll with a hole in its sheet. Ways go around the hole, so they are not straight."""
    low, high = hole_of_window()
    t, height = np.empty(0), np.empty(0)
    while len(t) < n:
        new_t, new_height = _draw_roll(n, rng)
        flat = np.column_stack([spiral_length(new_t), new_height])
        keep = ~np.all((flat > low) & (flat < high), axis=1)
        t = np.concatenate([t, new_t[keep]])
        height = np.concatenate([height, new_height[keep]])
    t, height = t[:n], height[:n]
    flat = np.column_stack([spiral_length(t), height])
    ways = ways_around(flat, low, high)
    return Shape(_noisy(_rolled(t, height), noise, rng), t, flat, ways)


def _house():
    """Dots on the surface of a small house: place, brightness, and the direction each faces."""
    rng = np.random.default_rng(1)  # always the same house
    dots, brightness, normals = [], [], []

    def face(corner, side_a, side_b, count, shade, normal):
        a = rng.uniform(size=(count, 2))
        dots.append(corner + a[:, :1] * side_a + a[:, 1:] * side_b)
        brightness.append(np.full(count, shade))
        normals.append(np.tile(np.array(normal) / np.linalg.norm(normal), (count, 1)))

    x, y, z = np.diag([2.0, 1.4, 1.2])
    base = np.array([-1.0, -0.7, -0.8])
    face(base, x, z, 260, 0.8, (0, -1, 0))  # front
    face(base + y, x, z, 260, 0.55, (0, 1, 0))  # back
    face(base, y, z, 180, 0.35, (-1, 0, 0))  # left
    face(base + x, y, z, 180, 0.95, (1, 0, 0))  # right
    slope = np.array([0, 0.7, 0.8])
    face(base + z, x, slope, 260, 1.0, (0, -0.8, 0.7))  # roof
    face(base + z + y, x, slope * [1, -1, 1], 260, 0.45, (0, 0.8, 0.7))
    chimney = base + z + [1.5, 0.2, 0.1]
    up = np.array([0, 0, 0.9])
    face(chimney, np.array([0.25, 0, 0]), up, 60, 0.2, (0, -1, 0))
    face(chimney + [0.25, 0, 0], np.array([0, 0.25, 0]), up, 60, 1.0, (1, 0, 0))
    door, window_at = base + [0.2, -0.01, 0], base + [1.2, -0.01, 0.5]
    face(door, np.array([0.35, 0, 0]), np.array([0, 0, 0.7]), 80, 0.05, (0, -1, 0))
    face(window_at, np.array([0.4, 0, 0]), np.array([0, 0, 0.35]), 60, 0.1, (0, -1, 0))
    return np.concatenate(dots), np.concatenate(brightness), np.concatenate(normals)


def picture(house, turn, tilt, size=20, blur=1.1):
    """Grey picture (size x size, 0 to 1) of the house, turned and tilted (radians)."""
    dots, brightness, normals = house
    ct, st, cp, sp = np.cos(turn), np.sin(turn), np.cos(tilt), np.sin(tilt)
    # Turn about the upright axis, then tilt. The viewer looks along the second axis.
    rotate = np.array([[ct, st, 0], [-st * cp, ct * cp, sp], [st * sp, -ct * sp, cp]])
    placed, facing = dots @ rotate.T, normals @ rotate.T
    seen = np.clip(-facing[:, 1], 0, None)  # sides that look away give no light
    column = (placed[:, 0] / 3.4 + 0.5) * size
    row = (0.5 - placed[:, 2] / 3.4) * size
    # Each dot is a soft spot, so that the picture changes smoothly with the angles.
    centres = np.arange(size) + 0.5
    spot_x = np.exp(-((centres - column[:, None]) ** 2) / (2 * blur**2))
    spot_y = np.exp(-((centres - row[:, None]) ** 2) / (2 * blur**2))
    light = (spot_y * (seen * brightness)[:, None]).T @ spot_x
    weight = (spot_y * seen[:, None]).T @ spot_x
    return light / (weight + 0.6)  # the 0.6 keeps the empty background dark


def pictures(n, noise, rng):
    """Pictures of the house: 400 pixels per point, but only two things change, the angles."""
    turn = np.radians(80) * (2 * rng.uniform(size=n) - 1)
    tilt = np.radians(30) * (2 * rng.uniform(size=n) - 1)
    house = _house()
    pixels = np.array([picture(house, a, b).ravel() for a, b in zip(turn, tilt)])
    angles = np.column_stack([turn, tilt])
    return Shape(_noisy(pixels, noise, rng), np.degrees(turn), hidden=angles)


SHAPES = {
    "roll": roll,
    "s": s_curve,
    "bowl": bowl,
    "tube": tube,
    "window": window,
    "pictures": pictures,
}
