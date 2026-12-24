"""The words and numbers of the result, checked against a result put together by hand."""

import matplotlib.image
import numpy as np
import pytest

from unroll.graph import distances, plain, traffic, ways
from unroll.maps import flat_map, map_error, misfit, way_error
from unroll.repair import Candidate, Result
from unroll.report import TESTED, _most_frequent, _numbers, save_picture, summary, truth_line
from unroll.shapes import Shape, roll

X = roll(100, 0.1, np.random.RandomState(0)).points
D = distances(X)


def candidate(k, repair, edges, value, links=0, busiest=0.1):
    W = ways(D, edges)
    return Candidate(k, repair, edges, W, flat_map(W), value, links, busiest)


def without_two(edges):
    """The graph without its busiest edge and one other."""
    load = np.triu(traffic(*ways(D, edges, via=True)))
    less = edges.copy()
    for place in (np.argmax(load), np.argmax(np.triu(edges))):
        i, j = np.unravel_index(place, edges.shape)
        less[i, j] = less[j, i] = False
    return less, load.max()


USUAL = candidate(8, "plain", plain(D, 8), 0.2)
BEFORE = candidate(12, "plain", plain(D, 12), 0.3)
LESS, SHARE = without_two(BEFORE.edges)
REPAIRED = candidate(12, "plane 30", LESS, 0.004)


def result(answer="repaired", chosen=REPAIRED, before=BEFORE, usual=USUAL):
    return Result(usual, chosen, before, before.edges & ~chosen.edges, answer)


def test_the_table_shows_the_best_usual_graph_the_repaired_one_and_the_repair():
    rows = [line.split()[-3:] for line in summary(X, result())[1:4]]
    edges = [str(int(c.edges.sum()) // 2) for c in (USUAL, BEFORE, REPAIRED)]
    assert rows == [
        ["8", edges[0], "0.2000"],
        ["12", edges[1], "0.3000"],
        ["12", edges[2], "0.0040"],
    ]
    same = summary(X, result(before=USUAL))
    assert [line.split()[-3] for line in same[1:3]] == ["8", "12"] and same[3] == ""


def test_what_was_removed():
    text = "\n".join(summary(X, result()))
    assert "The usual map cannot be trusted. 2 of the edges with 12 neighbours" in text
    assert "You can trust the distances on the map (misfit at most 0.006)." in text
    assert f"The busiest of them carried {SHARE:.0%} of all ways" in text
    assert "within 30 degrees" in text


def test_a_usual_map_that_only_hangs_on_one_edge():
    # It did fit, so nobody may say that the removed edges were short cuts.
    hangs = candidate(12, "plain", plain(D, 12), 0.002, busiest=0.45)
    text = "\n".join(summary(X, result(before=hangs, usual=hangs)))
    assert "The usual map with 12 neighbours hangs on one edge: it carries 45% of all ways." in text
    assert "Without 2 of the edges the map still fits, and none carries more than 10%." in text
    assert "short cuts" not in text and "You can trust the distances" in text


def test_too_few_points_to_be_sure():
    few = summary(X[: TESTED - 1], result("fits", USUAL, USUAL))
    assert "You can trust" not in "\n".join(few) and few[-1].startswith("or more. With 99 it is")
    assert "You can trust" in summary(X[:TESTED], result("fits", USUAL, USUAL))[-1]


def test_nothing_to_repair():
    good = candidate(8, "plain", plain(D, 8), 0.004)
    lines = summary(X, result("fits", good, good, good))
    assert lines[-2] == "Nothing to repair: the usual map fits."
    assert lines[-1] == "You can trust the distances on the map (misfit at most 0.006)."


@pytest.mark.parametrize(
    "value, links, busiest, words",
    [
        (0.05, 0, 0.10, ["Ways and map disagree: misfit 0.0500, the limit is 0.006."]),
        (0.004, 3, 0.10, ["was in pieces. Links added to join them: 3."]),
        (0.004, 0, 0.42, ["One edge carries 42% of all ways"]),
        (0.05, 1, 0.42, ["misfit 0.0500", "join them: 1.", "carries 42% of all ways"]),
    ],
)
def test_no_map_can_be_trusted_and_why(value, links, busiest, words):
    shown = candidate(8, "plain", plain(D, 8), value, links, busiest)
    lines = summary(X, result("no map", shown, shown, shown))
    text = "\n".join(lines)
    assert "No map with 2 dimensions can be trusted" in text and "You can trust" not in text
    assert "8, 12, 20 neighbours" in text
    assert text.count("\n- ") == len(words) and all(w in text for w in words)
    # A map that fits and has one busy edge can be right: a strip or a line looks like that.
    assert ("a long, thin strip" in text) == (value <= 0.006 and not links)
    assert ("too few points or too much noise" in text) == (value > 0.006 or links > 0)
    for dims, line in enumerate(lines[-5:], start=1):  # other dimensions of the shown graph
        assert line.split() == [str(dims), f"{misfit(shown.W, flat_map(shown.W, dims)):.4f}"]


def test_the_truth_names_both_maps():
    truth = roll(100, 0.1, np.random.RandomState(0))
    errors = [map_error(c.map, truth.flat) for c in (USUAL, REPAIRED)]
    expected = f"usual map {errors[0]:.3f}, repaired {errors[1]:.3f}."
    assert truth_line(result(), truth) == f"Map error against the truth: {expected}"
    only_ways = Shape(X, truth.color, ways=truth.ways)
    first = f"Way error against the truth: usual map {way_error(USUAL.W, truth.ways):.3f}"
    assert truth_line(result(), only_ways).startswith(first)
    alone = result("fits", USUAL, USUAL)
    assert truth_line(alone, truth) == f"Map error against the truth: {errors[0]:.3f}."
    assert truth_line(alone, Shape(X, truth.color)) is None


def test_distances_in_the_picture_look_like_distances(tmp_path):
    corners = np.array([[0, 0], [8, 0], [0, 2], [8, 2]], dtype=float)
    save_picture(tmp_path / "map.png", corners)
    pixels = matplotlib.image.imread(tmp_path / "map.png")[:, :, :3]
    dots = np.all(np.abs(pixels - np.array([0, 0x72, 0xB2]) / 255) < 0.02, axis=2)
    down, right = np.nonzero(dots)
    size = 6  # a dot is about 5 pixels wide
    assert (np.ptp(right) - size) / (np.ptp(down) - size) == pytest.approx(4, rel=0.05)


def test_the_most_frequent_names_get_a_colour():
    names = np.array([name for i, name in enumerate("ihgfedcba") for _ in range(i + 1)])
    assert list(_most_frequent(names)) == list("abcdefgh")  # "i" is there only once


def test_a_column_of_numbers_with_gaps():
    values = _numbers(["1", "2.5", "NA", "nan", "-3", "4", "inf", "1.7e308", "6"])
    assert np.array_equal(values, [1, 2.5, np.nan, np.nan, -3, 4, *[np.nan] * 2, 6], equal_nan=True)
    assert _numbers(["1", "north", "south", "2"]) is None  # half of them words


def test_points_without_a_number_are_grey(tmp_path):
    corners = np.array([[0, 0], [8, 0], [0, 2], [8, 2]], dtype=float)

    def grey(name, color):
        save_picture(tmp_path / name, corners, color, "c")
        pixels = matplotlib.image.imread(tmp_path / name)[:, :, :3]
        return np.all(np.abs(pixels - 0xBB / 255) < 0.02, axis=2).sum()

    assert grey("gap.png", ["1", "NA", "3", "4"]) > grey("all.png", ["1", "2", "3", "4"]) + 20


def test_a_dollar_sign_is_no_formula(tmp_path):
    corners = np.array([[0, 0], [8, 0], [0, 2], [8, 2]], dtype=float)
    save_picture(tmp_path / "text.png", corners, ["$x^$", "$x^$", "a", "a"], "$a^$")
    save_picture(tmp_path / "numbers.png", corners, ["1", "2", "3", "4"], "$a^$")
    assert (tmp_path / "text.png").exists() and (tmp_path / "numbers.png").exists()
