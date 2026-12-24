import numpy as np
import pytest
from scipy.sparse.csgraph import shortest_path
from sklearn.datasets import make_swiss_roll

from unroll.graph import distances
from unroll.shapes import (
    SHAPES,
    _house,
    hole_of_window,
    picture,
    spiral_length,
    ways_around,
)


def test_roll_is_the_roll_of_scikit_learn():
    ours = SHAPES["roll"](500, 0.03, np.random.RandomState(42))
    theirs, t = make_swiss_roll(500, noise=0.03, random_state=42)
    assert np.array_equal(ours.points, theirs)
    assert np.array_equal(ours.color, t)


def test_length_along_the_spiral():
    t = np.linspace(0, 12, 200_001)
    fine = np.column_stack([t * np.cos(t), t * np.sin(t)])
    summed = np.linalg.norm(np.diff(fine, axis=0), axis=1).sum()
    assert spiral_length(12.0) == pytest.approx(summed, rel=1e-8)


@pytest.mark.parametrize("name", ["roll", "s", "bowl", "tube"])
def test_short_ways_are_as_long_as_the_distance(name):
    shape = SHAPES[name](800, 0.0, np.random.RandomState(0))
    D = distances(shape.points)
    np.fill_diagonal(D, np.inf)
    i, j = np.arange(800), D.argmin(axis=1)
    assert np.allclose(shape.ways[i, j], D[i, j], rtol=0.01)
    assert np.all(shape.ways >= distances(shape.points) - 1e-9)


def test_truth_belongs_to_the_points_before_the_noise():
    for name in ("roll", "s", "bowl", "tube", "window"):
        quiet = SHAPES[name](60, 0.0, np.random.RandomState(1))
        loud = SHAPES[name](60, 0.5, np.random.RandomState(1))
        assert np.array_equal(quiet.ways, loud.ways)
        assert not np.array_equal(quiet.points, loud.points)


def test_way_around_a_rectangle_by_hand():
    flat = np.array([[0.0, 1.5], [3.0, 1.5], [0.0, 0.0]])
    ways = ways_around(flat, np.array([1.0, 1.0]), np.array([2.0, 2.0]))
    over_two_corners = np.sqrt(1.25) + 1 + np.sqrt(1.25)
    assert ways[0, 1] == pytest.approx(over_two_corners)
    assert ways[0, 2] == pytest.approx(1.5)  # nothing in the way


def test_no_way_around_needs_three_corners():
    rng = np.random.default_rng(0)
    low, high = np.array([1.0, 1.0]), np.array([4.0, 2.0])
    flat = rng.uniform((0, 0), (5, 3), size=(400, 2))
    flat = flat[~np.all((flat > low) & (flat < high), axis=1)]
    ways = ways_around(flat, low, high)
    corners = np.array([low, [4, 1], high, [1, 2]])
    # A way over more corners is the sum of two ways that meet at one of them.
    to = ways_around(np.concatenate([corners, flat]), low, high)[:4, 4:]
    over = np.min([to[c][:, None] + to[c][None] for c in range(4)], axis=0)
    assert np.all(over >= ways - 1e-9)


def _visible(p, q):
    """Slow check: no point of the line p-q lies inside the square from 1 to 2."""
    dots = p + np.linspace(0, 1, 801)[:, None] * (q - p)
    return not np.any(np.all((dots > 1 + 1e-9) & (dots < 2 - 1e-9), axis=1))


def test_ways_around_match_a_slow_search():
    pairs = np.array([[0.2, 1.3], [2.9, 1.8], [1.4, 0.1], [1.7, 2.6], [0.1, 0.2], [2.8, 2.9]])
    step = np.linspace(1, 2, 9)
    rim = [(x, y) for x in step for y in (1.0, 2.0)] + [(x, y) for x in (1.0, 2.0) for y in step]
    nodes = np.concatenate([pairs, np.array(sorted(set(rim)))])
    graph = np.array(
        [[np.linalg.norm(p - q) if _visible(p, q) else np.inf for q in nodes] for p in nodes]
    )
    slow = shortest_path(np.where(np.isfinite(graph), graph, 0))[:6, :6]
    fast = ways_around(pairs, np.array([1.0, 1.0]), np.array([2.0, 2.0]))
    assert np.allclose(fast, slow, atol=1e-2)


def test_window_has_its_hole():
    shape = SHAPES["window"](300, 0.0, np.random.RandomState(0))
    low, high = hole_of_window()
    start, end = spiral_length(1.5 * np.pi), spiral_length(4.5 * np.pi)
    assert low == pytest.approx([(2 * start + end) / 3, 7])  # the middle third, both ways
    assert high == pytest.approx([(start + 2 * end) / 3, 14])
    assert len(shape.points) == 300
    assert not np.any(np.all((shape.flat > low) & (shape.flat < high), axis=1))
    straight = distances(shape.flat)
    assert np.all(shape.ways >= straight - 1e-9)
    assert np.any(shape.ways > straight + 1)


def test_pictures():
    house = _house()
    once, again = picture(house, 0.5, 0.3), picture(house, 0.5, 0.3)
    assert np.array_equal(once, again)
    assert once.shape == (20, 20)
    assert once.min() >= 0 and once.max() <= 1 and once.max() > 0.5
    assert not np.allclose(once, picture(house, -0.5, 0.3))
    shape = SHAPES["pictures"](5, 0.0, np.random.RandomState(0))
    assert shape.points.shape == (5, 400)
    assert np.abs(shape.hidden[:, 0]).max() <= np.radians(80)
    assert np.abs(shape.hidden[:, 1]).max() <= np.radians(30)
