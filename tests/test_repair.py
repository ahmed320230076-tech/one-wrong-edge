import re
from pathlib import Path

import numpy as np
import pytest

from unroll import repair
from unroll.graph import count, distances, join, nearest, pieces, plain, traffic, ways, wrong_edges
from unroll.maps import map_error
from unroll.shapes import SHAPES, roll


def test_one_wrong_edge_ruins_the_map_and_is_removed(clean_roll, short_cut):
    result = repair.unroll(clean_roll.points, ks=(8,), extra=[short_cut])
    assert map_error(result.plain.map, clean_roll.flat) > 0.2
    assert map_error(result.chosen.map, clean_roll.flat) < 0.05
    assert result.answer == "repaired"
    assert result.removed[short_cut]
    assert count(result.removed) == 1


def test_a_right_graph_is_left_alone(clean_roll):
    D = distances(clean_roll.points)
    assert not wrong_edges(plain(D, 8), D, clean_roll.ways).any()
    result = repair.unroll(clean_roll.points, ks=(8,))
    assert result.answer == "fits"
    assert result.chosen is result.plain
    assert not result.removed.any()


@pytest.mark.parametrize("name", ["bowl", "tube"])
def test_shapes_without_a_flat_map(name):
    shape = SHAPES[name](300, 0.1, np.random.RandomState(0))
    result = repair.unroll(shape.points)
    assert result.answer == "no map"
    assert result.chosen is result.plain  # nothing is changed


def test_turning_moving_and_scaling_changes_nothing():
    points = roll(250, 0.3, np.random.RandomState(2)).points
    turn = np.linalg.qr(np.random.default_rng(0).standard_normal((3, 3)))[0]
    moved = 7 * points @ turn + [5, -3, 100]
    before = repair.candidates(points, distances(points), ks=(10,))
    after = repair.candidates(moved, distances(moved), ks=(10,))
    for a, b in zip(before, after):
        assert np.array_equal(a.edges, b.edges), a.repair
        assert b.misfit == pytest.approx(a.misfit, rel=1e-6)


def test_no_graph_falls_into_pieces():
    points = roll(150, 1.0, np.random.RandomState(0)).points
    D = distances(points)
    for candidate in repair.candidates(points, D, ks=(3, 500), limits=(5,)):
        assert pieces(candidate.edges).max() == 0, candidate.repair
        assert np.isfinite(candidate.W).all()
        assert candidate.k in (3, 149)  # k is capped


def test_fifteen_graphs_are_compared(clean_roll):
    found = repair.candidates(clean_roll.points, distances(clean_roll.points))
    repairs = ["plain", "mutual", "plane 45", "plane 30", "plane 20"]
    assert [(c.k, c.repair) for c in found] == [(k, r) for k in (8, 12, 20) for r in repairs]


def test_two_groups_hang_on_one_link():
    points = np.random.default_rng(0).uniform(size=(40, 2))
    points[20:] += 10
    D = distances(points)
    found = {c.repair: c for c in repair.candidates(points, D, ks=(4,), limits=(45,))}
    assert found["plain"].links == found["plane 45"].links == 1
    assert found["mutual"].links >= 1  # more pieces to start with
    between = D[:20, 20:]
    link = np.unravel_index(np.argmin(between), between.shape)  # the shortest one possible
    assert found["plain"].edges[link[0], 20 + link[1]]

    assert found["plain"].busiest == pytest.approx(20 * 20 / (40 * 39 / 2))  # all ways between


def test_every_graph_knows_its_busiest_edge(clean_roll, short_cut):
    D = distances(clean_roll.points)
    found = repair.candidates(clean_roll.points, D, ks=(8,), extra=[short_cut])
    for c in found:
        assert c.busiest == traffic(*ways(D, c.edges, via=True)).max(), c.repair
    assert found[0].busiest == traffic(*ways(D, found[0].edges, via=True))[short_cut]


def test_steepness_takes_the_worse_end():
    flat = [[x, y, 0] for x in (0, 1) for y in (-1, 0, 1)]  # lies in the x-y plane
    upright = [[5, y, z] for y in (-1, 0, 1) for z in (0, 1)]  # lies in the y-z plane
    X = np.array(flat + upright, dtype=float)
    edges = np.zeros((12, 12), dtype=bool)
    edges[:6, :6] = edges[6:, 6:] = True
    np.fill_diagonal(edges, False)
    a, b = flat.index([1, 0, 0]), 6 + upright.index([5, 0, 0])
    for i, j in ((a, b), (b, a)):  # along x: in the first plane, straight out of the second
        assert repair.steepness(X, edges, i, j) == pytest.approx(1)
    assert repair.steepness(X, edges, 0, a) == pytest.approx(0)


def test_a_torn_graph_is_joined_by_edges_of_its_own():
    points = roll(150, 0.1, np.random.RandomState(1)).points
    D = distances(points)
    kept, lost = repair.plane_check(points, D, plain(D, 8), 20)
    assert pieces(kept).max() == 1  # in two pieces
    found = repair.candidates(points, D, ks=(8,), limits=(20,))[-1]
    assert found.links == 1
    assert np.array_equal(found.edges, repair._linked(D, kept, lost)[0])  # the least steep one
    assert not np.array_equal(found.edges, repair._linked(D, kept)[0])  # not the shortest one


def test_the_least_steep_edge_joins_two_layers():
    grid = [[x, y] for x in range(5) for y in range(5)]
    X = np.array([[x, y, z] for z in (0, 3) for x, y in grid], dtype=float)
    D = distances(X)
    edges = (D > 0) & (D < 1.5)  # inside each layer
    upright, slanted = (12, 37), (0, 25 + grid.index([2, 0]))  # 90 and 56 degrees
    for i, j in (upright, slanted):
        edges[i, j] = edges[j, i] = True
    kept, lost = repair.plane_check(X, D, edges, limit=45)
    assert not kept[slanted] and not kept[upright]
    assert lost.tolist() == [list(slanted), list(upright)]  # the least steep first
    whole, links = repair._linked(D, kept, lost)
    assert whole[slanted] and not whole[upright] and links == 1


def test_neighbours_in_a_line_do_not_make_a_plane():
    flat = np.array([[x, y, 0] for x in range(4) for y in range(4)], dtype=float)
    X = flat @ np.linalg.qr(np.random.default_rng(1).standard_normal((3, 3)))[0]
    lines = np.abs(flat[:, None] - flat[None]).sum(axis=2) == 1
    lines &= flat[:, None, 1] == flat[None, :, 1]  # edges along x only
    i, j = np.array([5]), np.array([6])  # a step along y stays in the sheet
    assert repair.steepness(X, lines, i, j) == pytest.approx(0, abs=1e-9)


def test_planes_are_computed_again():
    shape = roll(300, 0.3, np.random.RandomState(1))
    D = distances(shape.points)
    usual = join(D, plain(D, 20))

    def wrong_left(**how):
        kept, _ = repair.plane_check(shape.points, D, usual, 30, **how)
        return count(wrong_edges(kept, D, shape.ways))

    assert wrong_left() < wrong_left(rounds=1)

    # Three rounds: a slow version that goes round by round.
    present = usual & nearest(np.where(usual, D, np.inf), 8)
    present |= present.T
    i, j = np.nonzero(np.triu(usual))
    after = []
    for _ in range(3):
        keep = repair.steepness(shape.points, present, i, j) <= np.sin(np.radians(30))
        present = np.zeros_like(usual)
        present[i[keep], j[keep]] = present[j[keep], i[keep]] = True
        after.append(present)
    assert np.array_equal(repair.plane_check(shape.points, D, usual, 30)[0], after[2])
    assert not np.array_equal(after[1], after[2])


def test_the_first_planes_come_from_the_nearest_edges():
    shape = roll(300, 0.3, np.random.RandomState(1))
    D = distances(shape.points)
    usual = plain(D, 20)

    def kept(edges, **how):
        return repair.plane_check(shape.points, D, edges, 30, rounds=1, **how)[0]

    # With one round, all 20 neighbours give other planes than the nearest 8 of them.
    near = nearest(np.where(usual, D, np.inf), 8)
    i, j = np.nonzero(np.triu(usual))
    steep = repair.steepness(shape.points, near | near.T, i, j)
    expected = np.zeros_like(usual)
    expected[i, j] = expected[j, i] = steep <= np.sin(np.radians(30))
    assert np.array_equal(kept(usual), expected)
    assert not np.array_equal(kept(usual, first=20), expected)


def test_cutting_removes_the_wrong_edge_and_never_the_only_link(clean_roll, short_cut, monkeypatch):
    D = distances(clean_roll.points)
    edges = plain(D, 8)
    edges[short_cut] = edges[short_cut[::-1]] = True
    assert not repair.cut_busiest(D, edges, most=3)[short_cut]
    right = plain(D, 8)  # every cut makes this one worse, so the best is the first
    assert np.array_equal(repair.cut_busiest(D, right, most=3), right)

    # Two groups and one link between them: the busiest edge of all, and not to be cut.
    points = np.random.default_rng(0).uniform(size=(60, 2))
    points[30:] += 3
    d = distances(points)
    seen = []

    def watched(dist, graph, via=False):
        seen.append(int(pieces(graph).max()) + 1)
        return ways(dist, graph, via)

    monkeypatch.setattr(repair, "ways", watched)
    repair.cut_busiest(d, join(d, plain(d, 5)), most=8)
    assert len(seen) > 8 and set(seen) == {1}


@pytest.mark.parametrize(
    "misfit, links, busiest, trusted",
    [
        (repair.FITS, 0, repair.THREAD, True),  # both limits are still inside
        (repair.FITS * 1.001, 0, 0.1, False),
        (0.0001, 0, repair.THREAD * 1.001, False),  # hangs by a thread
        (0.0001, 1, 0.1, False),  # was in pieces
    ],
)
def test_when_a_map_can_be_trusted(misfit, links, busiest, trusted):
    nothing = np.zeros((2, 2))
    found = repair.Candidate(8, "plain", nothing, nothing, nothing, misfit, links, busiest)
    assert found.trusted == trusted


def test_the_page_uses_the_same_numbers():
    page = (Path(__file__).parents[1] / "web" / "unroll.js").read_text(encoding="utf-8")
    found = dict(re.findall(r"const (NEIGHBOURS|LIMITS|FITS|THREAD) = \[?([\d., ]+)\]?;", page))
    numbers = {name: tuple(map(float, text.split(","))) for name, text in found.items()}
    assert numbers == {
        "NEIGHBOURS": repair.KS,
        "LIMITS": repair.LIMITS,
        "FITS": (repair.FITS,),
        "THREAD": (repair.THREAD,),
    }


GOOD, BETTER, BAD = (0.004, 0, 0.1), (0.001, 0, 0.1), (0.2, 0, 0.1)
THREAD, PIECES = (0.0001, 0, 0.9), (0.0001, 2, 0.1)  # small misfits, but not to be trusted


@pytest.mark.parametrize(
    "plains, mutuals, answer, k",
    [
        ([GOOD, BAD], [BETTER, BETTER], "fits", 5),  # a map that can be trusted stays
        ([GOOD, BETTER], [BAD, BAD], "fits", 7),
        ([THREAD, GOOD], [BETTER, BAD], "fits", 7),
        ([BAD, BAD], [GOOD, BETTER], "repaired", 7),
        ([BAD, THREAD], [GOOD, THREAD], "repaired", 5),
        ([PIECES, BAD], [PIECES, GOOD], "repaired", 7),
        ([BAD, (0.1, 0, 0.1)], [THREAD, PIECES], "no map", 7),  # the best usual one is shown
        ([THREAD, BAD], [BAD, PIECES], "no map", 5),
    ],
)
def test_the_rule(monkeypatch, plains, mutuals, answer, k):
    X = np.random.default_rng(0).uniform(size=(20, 2))
    D = distances(X)

    def one(k, name, numbers):
        edges = plain(D, k) if name == "plain" else repair.mutual(D, k)
        return repair.Candidate(k, name, edges, D, X, *numbers)

    def fake(*_):
        for k, usual, mutual in zip((5, 7), plains, mutuals):
            yield one(k, "plain", usual)
            yield one(k, "mutual", mutual)

    monkeypatch.setattr(repair, "_one_by_one", fake)
    result = repair.unroll(X)
    assert (result.answer, result.chosen.k) == (answer, k)
    assert result.chosen.repair == ("mutual" if answer == "repaired" else "plain")
    if answer != "repaired":
        assert result.plain is result.chosen
    # Compared with the usual graph of as many neighbours as the chosen one.
    assert (result.before.k, result.before.repair) == (k, "plain")
    assert np.array_equal(result.removed, result.before.edges & ~result.chosen.edges)


def test_the_usual_graph_to_compare_with_has_the_smallest_misfit():
    points = roll(200, 0.1, np.random.RandomState(1)).points
    result = repair.unroll(points)
    plains = repair.candidates(points, distances(points), limits=())[::2]
    assert [c.repair for c in plains] == ["plain"] * 3
    assert result.answer != "fits"
    assert result.plain.misfit == min(c.misfit for c in plains)
