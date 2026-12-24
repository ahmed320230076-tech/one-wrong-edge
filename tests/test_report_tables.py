"""The tables, from small hand-made CSV files whose results are worked out by hand."""

import csv
import json

import numpy as np
import pytest
from matplotlib import style
from matplotlib.colors import to_hex
from matplotlib.text import Text
from PIL import Image

import figures
import report
import run
import shapes
import simple

# Hand-made files.

USED = {"plain": "plain", "mutual": "mutual", "plane": "plane 45", "truth": "truth", "cut": "cut"}


def graph(noise, seed, kind, k, err, misfit, busiest=0.1, links=0, wrong=0, usual=0, chosen=0):
    """One line of repair.csv without its answer."""
    trusted = int(misfit <= 0.006 and busiest <= 0.25 and links == 0)
    return [noise, seed, k, USED[kind], links, misfit, busiest, trusted, err, err,
            wrong, 10 * k, 100 * k, usual, chosen]  # fmt: skip


def one_run(answer, lines):
    return [(*line, answer) for line in lines]


def repair_rows():
    """Noise 0.1, seeds 1000 to 1002, then noise 0.5. Cutting only for 1000 and 1001."""

    def hand(noise, seed, errs=((0.02, 0.001), (0.02, 0.002), (0.02, 0.003)), wrong=(0, 0, 0)):
        return [
            graph(noise, seed, "truth", k, e, m, wrong=w)
            for k, (e, m), w in zip((8, 12, 20), errs, wrong)
        ]

    n = 0.1
    first = one_run("repaired", [
        graph(n, 1000, "plain", 8, 0.40, 0.05),
        graph(n, 1000, "plain", 12, 0.30, 0.02, usual=1),
        graph(n, 1000, "plain", 20, 0.50, 0.2),
        graph(n, 1000, "mutual", 8, 0.05, 0.002, chosen=1),
        graph(n, 1000, "plane", 8, 0.08, 0.003),
        # The smallest misfit of the three is k = 20: that one is the map cleaned by hand.
        *hand(n, 1000, ((0.02, 0.001), (0.03, 0.002), (0.9, 0.0005)), (0, 0, 3)),
        graph(n, 1000, "cut", 8, 0.07, 0.003),
        graph(n, 1000, "cut", 12, 0.5, 0.1),
    ])  # fmt: skip
    second = one_run("fits", [
        graph(n, 1001, "plain", 8, 0.03, 0.001, usual=1, chosen=1),
        graph(n, 1001, "mutual", 8, 0.2, 0.004),
        graph(n, 1001, "plane", 8, 0.02, 0.002),
        *hand(n, 1001),
        graph(n, 1001, "cut", 8, 0.02, 0.002),
    ])  # fmt: skip
    third = one_run("repaired", [
        graph(n, 1002, "plain", 8, 0.60, 0.1),
        graph(n, 1002, "plain", 12, 0.45, 0.09, usual=1),
        graph(n, 1002, "mutual", 8, 0.5, 0.05),
        graph(n, 1002, "plane", 8, 0.55, 0.004, wrong=2, chosen=1),  # trusted, but wrong
        *hand(n, 1002, ((0.04, 0.001), (0.04, 0.002), (0.04, 0.003))),
    ])  # fmt: skip
    n = 0.5
    noisy = one_run("no map", [  # a right map was there, but it could not be trusted
        graph(n, 1000, "plain", 8, 0.6, 0.1, usual=1, chosen=1),
        graph(n, 1000, "mutual", 8, 0.07, 0.02),
        graph(n, 1000, "plane", 8, 0.09, 0.3),
        *hand(n, 1000),
        graph(n, 1000, "cut", 8, 0.05, 0.05),
    ]) + one_run("no map", [  # a good map that was refused
        graph(n, 1001, "plain", 8, 0.08, 0.01, usual=1, chosen=1),
        graph(n, 1001, "mutual", 8, 0.3, 0.05),
        graph(n, 1001, "plane", 8, 0.4, 0.3),
        *hand(n, 1001),
        graph(n, 1001, "cut", 8, 0.3, 0.05),
    ]) + one_run("repaired", [
        graph(n, 1002, "plain", 8, 0.5, 0.2, usual=1),
        graph(n, 1002, "mutual", 8, 0.04, 0.002, chosen=1),
        graph(n, 1002, "plane", 8, 0.3, 0.2),
        *hand(n, 1002),
    ])  # fmt: skip
    return first + second + third + noisy


def luck_rows():
    cases = {  # (noise, seed): (wrong edges, map error, misfit) for k = 5, 8 and 10
        (0.03, 42): ((0, 0.20, 0.03), (0, 0.028, 0.002), (7, 0.37, 0.05)),
        (0.03, 1000): ((0, 0.05, 0.004), (2, 0.36, 0.15), (13, 0.48, 0.26)),
        (0.03, 1001): ((3, 0.31, 0.04), (0, 0.03, 0.001), (4, 0.02, 0.002)),
        (0.03, 1002): ((0, 0.06, 0.001), (1, 0.05, 0.003), (9, 0.5, 0.3)),
    }
    return [
        (noise, seed, k, wrong, 1, error, misfit)
        for (noise, seed), lines in cases.items()
        for k, (wrong, error, misfit) in zip((5, 8, 10), lines)
    ]


def simple_rows(n=500):
    """The graphs of the simple ways: (misfit, map error, trusted) for seeds 1000, 1001, ..."""
    rolls = {
        # The opponents of the repair: 0.25, 0.03 and 0.09, then 0.55, 0.08 and 0.45.
        ("usual", 0.1): ((0.02, 0.25, 0), (0.001, 0.03, 1), (0.004, 0.09, 0)),
        ("usual", 0.5): ((0.05, 0.55, 0), (0.01, 0.08, 0), (0.04, 0.45, 0)),
        ("both", 0.1): ((0.002, 0.05, 1), (0.003, 0.02, 1), (0.004, 0.04, 1)),
        ("both", 0.5): ((0.005, 0.06, 1), (0.02, 0.3, 0), (0.003, 0.04, 1)),
        ("radius", 0.1): ((0.001, 0.03, 1), (0.002, 0.01, 1), (0.02, 0.5, 0)),
        ("radius", 0.5): ((0.05, 0.4, 0),) * 3,
    }
    # The runs of trust_rows: rolls with 100 points (seeds 1000 and 1001), 200 points, a bowl.
    new = {
        "usual": ((0.003, 0.05, 1), (0.2, 0.6, 0), (0.2, 0.6, 0), (0.004, None, 1)),
        "both": ((0.003, 0.05, 1), (0.004, 0.3, 1), (0.005, 0.02, 1), (0.02, None, 0)),
        "radius": ((0.2, 0.6, 0),) * 3 + ((0.02, None, 0),),
    }
    runs = (("roll", 100, 1000), ("roll", 100, 1001), ("roll", 200, 1000), ("bowl", 200, 1000))

    def row(shape, n, noise, seed, way, setting, found, smallest=1, chosen=1):
        misfit, error, trusted = found
        return (shape, n, noise, seed, way, setting, 0, misfit, 0.1, trusted, error, smallest,
                chosen)  # fmt: skip

    rows = []
    for (way, noise), three in rolls.items():
        for seed, found in zip((1000, 1001, 1002), three):
            # This one hangs on one edge. The rule takes another map instead, which is wrong.
            other = (way, noise, seed) == ("usual", 0.1, 1002)
            rows.append(row("roll", n, noise, seed, way, 5, found, chosen=int(not other)))
            if other:
                rows.append(row("roll", n, noise, seed, way, 6, (0.005, 0.2, 1), smallest=0))
    for way, four in new.items():
        rows += [row(s, size, 0.1, seed, way, 8, f) for (s, size, seed), f in zip(runs, four)]
    return rows


def one_edge_rows():
    cases = {  # added: (map error, share of pairs, misfit) for seeds 1000, 1001, 1002
        0: ((0.02, 0, 0.001), (0.02, 0, 0.001), (0.03, 0, 0.002)),
        1: ((0.2, 0.1, 0.03), (0.3, 0.2, 0.04), (0.9, 0.6, 0.5)),
        2: ((0.05, 0.3, 0.05), (0.4, 0.3, 0.06), (0.5, 0.3, 0.07)),
    }
    return [
        (1000 + i, added, 10, 2000, added, error, misfit, share, None, None)
        for added, lines in cases.items()
        for i, (error, share, misfit) in enumerate(lines)
    ]


def shape_row(shape, noise, seed, way, err, usual, chosen, answer, turn=None, tilt=None):
    return (shape, noise, seed, 8, "plain" if usual else "mutual", 0, 0.001, 0.1, 1, err, way,
            0, turn, tilt, int(usual), int(chosen), answer)  # fmt: skip


def shapes_rows(noisy_r2=((0.97, 0.89), (0.96, 0.88), (0.5, 0.5))):
    rows = [
        shape_row("roll", 0.1, 1000, 0.05, 0.03, True, True, "fits"),
        shape_row("roll", 0.1, 1001, 0.5, 0.4, True, False, "repaired"),
        shape_row("roll", 0.1, 1001, 0.1, 0.2, False, True, "repaired"),  # trusted, wrong
        shape_row("roll", 0.1, 1002, 0.2, 0.08, True, True, "no map"),  # good, refused
        shape_row("bowl", 0.1, 1000, 0.02, None, True, False, "repaired"),
        shape_row("bowl", 0.1, 1000, 0.08, None, False, True, "repaired"),  # made worse
        shape_row("bowl", 0.1, 1001, 0.02, None, True, True, "no map"),
        shape_row("bowl", 0.1, 1002, 0.02, None, True, True, "no map"),
    ]
    for seed, turn, tilt in ((1000, 0.9, 0.8), (1001, 0.98, 0.9), (1002, 0.99, 0.95)):
        rows.append(shape_row("pictures", 0.0, seed, None, None, True, True, "fits", turn, tilt))
    for seed, (turn, tilt), answer in zip((1000, 1001, 1002), noisy_r2,
                                          ("no map", "no map", "fits")):  # fmt: skip
        rows.append(shape_row("pictures", 0.05, seed, None, None, True, True, answer, turn, tilt))
    return rows


def limit_row(shape, n, seed, repair, misfit, busiest, err, right, links=0, best=1):
    return (shape, n, 0.1, seed, 8, repair, misfit, links, busiest, err, err, best, right)


def trust_rows():
    return [
        limit_row("roll", 100, 1000, "plain", 0.003, 0.1, 0.05, 1),
        limit_row("roll", 100, 1001, "plain", 0.004, 0.5, 0.64, 0),  # hangs by a thread
        limit_row("roll", 200, 1000, "plain", 0.2, 0.1, 0.6, 1),
        limit_row("roll", 200, 1000, "mutual", 0.005, 0.1, 0.02, 1, links=1, best=0),
        limit_row("bowl", 200, 1000, "plain", 0.004, 0.1, None, 0),
    ]


def limits_rows():
    """Misfit 0.004 and busiest edge 0.25 take the right map and leave the wrong one."""
    return [
        limit_row("roll", 100, 2000, "plain", 0.0035, 0.22, 0.05, 1),
        limit_row("roll", 100, 2001, "plain", 0.0045, 0.28, 0.5, 0),
    ]


def size_rows():
    def lines(n, noise, seed, usual, tool, answer, seconds):
        return [
            (n, noise, seed, graph_, 8, "plain", 0, 0.001, 0.1, 1, err, err, answer, seconds)
            for graph_, err in (("plain", usual), ("chosen", tool), ("truth", 0.02))
        ]

    return (
        lines(250, 0.3, 1000, 0.4, 0.05, "repaired", 1.0)
        + lines(250, 0.3, 1001, 0.05, 0.05, "fits", 2.0)
        + lines(250, 0.3, 1002, 0.5, 0.09, "no map", 9.0)
        + lines(500, 1.0, 1000, 0.6, 0.6, "no map", 4.0)
    )


def methods_rows():
    rows = []
    for noise, unroll_errors in ((0.03, (0.02, 0.03, 0.7)), (0.3, (0.5, 0.05, 0.6))):
        for i, seed in enumerate((1000, 1001, 1002)):
            rows.append((noise, seed, "PCA", None, 0.6, 0.9, 0.9, None, "ok"))
            for setting, errs, kept in ((6, (0.05, 0.5, 0.5), 0.9), (8, (0.2, 0.08, 0.3), 0.8)):
                rows.append((noise, seed, "Isomap", setting, errs[i], kept, 0.9, None, "ok"))
            rows.append((noise, seed, "UMAP", None, None, None, None, None, "not installed"))
            answer = ("repaired", "fits", "no map")[i]
            rows.append((noise, seed, "unroll", None, unroll_errors[i], 0.95, 0.9, answer, "ok"))
    return rows


def digits_rows():
    misfits = {42: (0.9, 0.31), 1000: (0.6, 0.3), 1001: (0.5, 0.2), 1002: (0.9, 0.4)}
    rows = []
    for seed, values in misfits.items():
        answer = {42: "fits", 1002: "repaired"}.get(seed, "no map")
        for dims, value in enumerate(values, 1):
            rows.append((seed, "unroll", 8, "plain", answer, dims, value, 0.9, 0.9))
            rows.append((seed, "isomap", 6, "plain", None, dims, value / 2, 0.9, 0.9))
    return rows


def write(folder, name, rows):
    folder.mkdir(exist_ok=True)
    run.write_files(folder, name, {f"{name}.csv": rows})


def fill_folder(folder):
    for name, rows in (
        ("one_edge", one_edge_rows()),
        ("luck", luck_rows()),
        ("repair", repair_rows()),
        ("limits", limits_rows()),
        ("trust", trust_rows()),
        ("simple", simple_rows()),
        ("shapes", shapes_rows()),
        ("size", size_rows()),
        ("methods", methods_rows()),
        ("digits", digits_rows()),
    ):
        write(folder, name, rows)
    return folder


@pytest.fixture
def results(tmp_path):
    return fill_folder(tmp_path / "results")


def cells(text):
    """The rows of the Markdown tables in a text, without their headers."""
    lines = text.splitlines()
    rows = []
    for before, line in zip(["", *lines], lines):
        if line.startswith("| ") and before.startswith("|") and set(line) - set("|-: "):
            rows.append([cell.strip() for cell in line.strip("|").split("|")])
    return rows


# The blocks, against numbers worked out by hand.


def test_one_edge(results):
    # Medians of three rolls: with one edge 0.3 (the mean would be 0.467).
    assert cells(report.one_edge_block(results)) == [
        ["0", "3 of 3", "0.020", "0%", "0.0010"],
        ["1", "0 of 3", "0.300", "20%", "0.0400"],
        ["2", "1 of 3", "0.400", "30%", "0.0600"],
    ]


def test_luck(results):
    block = report.luck_block(results)
    assert cells(block) == [
        ["5", "0", "2 of 3", "0.060", "not good (0.200)"],
        ["8", "1", "2 of 3", "0.050", "good (0.028)"],
        ["10", "9", "1 of 3", "0.480", "not good (0.370)"],
        ["The best for each roll, chosen with the truth", "1", "3 of 3", "0.050", "good (0.028)"],
        ["The best for each roll, chosen by the misfit", "0", "3 of 3", "0.050", "good (0.028)"],
    ]
    assert "on 3 test rolls (500 points, noise 0.03)" in block


def test_the_usual_map_really_gets_so_many_settings():
    assert f"best of {len(simple.KS)} settings" in report.ROLES["usual"]
    assert len(simple.KS) == 23 and simple.KS[0] == 2


def test_repair(results):
    block = report.repair_block(results)
    assert cells(block) == [
        ["0.1", "1 (0.400)", "2 (0.090)", "1 (0.200)", "2 (0.050)", "3, 1 wrong", "2 (0.040)"],
        ["0.5", "1 (0.500)", "1 (0.450)", "2 (0.070)", "2 (0.080)", "1, 0 wrong", "3 (0.020)"],
    ]
    assert "Good maps of 3 test rolls" in block and "2 to 24 neighbours" in block
    half = report.middle_half(results)
    assert cells(half)[0][1] == "0.400 (0.215 to 0.500)"
    assert "wrong edges again (noise 0.1: 1 of 3 rolls, median 3 in each of these)" in half


def test_a_roll_without_its_usual_map_is_an_error(results):
    add_seed(results, "repair.csv", "1000", "1003")
    with pytest.raises(report.ReportError, match="simple.csv lacks seed 1003"):
        report.repair_block(results)


def test_every_noise_level_needs_the_same_rolls(results):
    add_seed(results, "simple.csv", "1000", "1003")
    add_seed(results, "repair.csv", "1000", "1003", noise="0.100000")
    with pytest.raises(report.ReportError, match=r"same number of rolls everywhere: \[3, 4\]"):
        report.repair_block(results)


def test_ways(results):
    # Good and trusted at noise 0.1 and 0.5, map error at noise 0.1, right and wrong on new data.
    block = report.ways_block(results)
    own = "8, 12 or 20 neighbours"
    assert cells(block) == [
        ["Usual graph, 2 to 24 neighbours", "23", "1", "0", "0.200", "1", "1"],
        ["All points within a radius, 16 radii", "16", "2", "0", "0.030", "0", "0"],
        ["Both ends must choose, 2 to 24 neighbours", "23", "3", "2", "0.040", "2", "1"],
        [f"Both ends must choose, {own}", "3", "1", "1", "0.200", "0", "0"],
        [f"Plane check, {own}", "9", "2", "0", "0.080", "0", "0"],
        ["This tool", "15", "2", "1", "0.050", "1", "1"],
        ["Cut the busiest edge", "up to 82", "2 of 2", "0 of 2", "0.045", "-", "-"],
    ]
    assert "the 4 data sets of" in block and "tried on 2 of them" in block
    wrong = block.split("Trusted but wrong on the rolls: ")[1]
    assert "usual graph, 2 to 24 neighbours: 1 of 2; both ends must choose, 8" in wrong
    assert "plane check, 8, 12 or 20 neighbours: 1 of 3; this tool: 1 of 4." in wrong


def test_new_data_have_the_same_numbers_in_both_tables(results):
    everything = cells(report.trust_block(results))[-1]
    right, wrong = report.right_and_wrong(report.way_on_new_data(results, "tool"))
    assert (str(right + wrong), f"{wrong} of {right + wrong}") == (everything[3], everything[4])


def test_shapes(results):
    block = report.shapes_block(results)
    assert cells(block) == [
        ["Swiss roll", "1", "1", "1", "1", "0.200", "0.100", "0"],
        ["Half ball (bowl)", "0", "1", "2", "1", "0.020", "0.020", "1"],
        ["Pictures of a house", "3", "0", "0", "-", "-", "-", "-"],
        ["The same with noise", "1", "0", "2", "-", "-", "-", "-"],
    ]
    assert "Each shape 3 times" in block and "not trusted: Swiss roll 1 of 2." in block
    assert "pictures of a house: turn 0.98, tilt 0.90; the same with noise: turn 0.96" in block


def test_made_worse_needs_more_than_a_hair():
    def run_(before, after):
        common = {"map_error": 0.05, "answer": "repaired"}
        return [
            common | {"usual": 1, "chosen": 0, "way_error": before},
            common | {"usual": 0, "chosen": 1, "way_error": after},
        ]

    runs = {1000: run_(0.02, 0.024), 1001: run_(0.02, 0.026), 1002: run_(0.4, 0.02)}
    assert report.shape_line("roll", 0.1, runs)[-1] == 1


def test_trust(results):
    assert cells(report.trust_block(results)) == [
        ["100", "2", "1", "1", "0 of 1", "2", "1 of 2"],
        ["200", "2", "1", "1", "1 of 1", "2", "1 of 2"],
        ["All", "4", "2", "2", "1 of 2", "4", "2 of 4"],
    ]
    assert cells(report.trust_by_shape(results))[1][:3] == ["Half ball (bowl)", "0.1", "1"]


def test_the_limits(results):
    block = report.limits_table(results)
    row = next(r for r in cells(block) if r[0] == "0.004")
    assert row[1:4] == ["0 / 0", "1 / 0", "1 / 0"]
    assert "takes misfit 0.004 and busiest edge 0.25: NOT the same" in block


def test_size(results):
    assert cells(report.size_block(results)) == [
        ["250", "0.3", "1 of 3", "3 of 3", "2, 0 wrong", "0.050", "0.020", "2.0"],
        ["500", "1", "0 of 1", "0 of 1", "0, 0 wrong", "0.600", "0.020", "4.0"],
    ]


def test_methods(results):
    block = report.methods_block(results)
    assert cells(block) == [
        ["PCA", "0 (0.600)", "0 (0.600)", "-", "0.900"],
        ["Isomap", "2 (0.080)", "1 (0.200)", "8", "0.800"],
        ["UMAP", "not installed", "-", "-", "-"],
        ["This tool (without the truth)", "2 (0.030)", "2 (0.030)", "-", "0.950"],
    ]
    assert "of 3 test rolls with 500 points and noise 0.03" in block
    assert "no map can be trusted on 1 of 3 rolls, and trusted a wrong map on 0 of 3" in block
    assert cells(report.methods_all_noise(results))[-1][:2] == [
        "This tool (without the truth)",
        "1 (0.500)",
    ]


def test_digits(results):
    block = report.digits_block(results)
    assert cells(block) == [["1", "0.6000", "0.9000"], ["2", "0.3000", "0.3100"]]
    assert "3 samples" in block and "no map can be trusted: 2 of 3" in block
    assert "repaired: 1 of 3" in block and "nothing to repair: 0 of 3" in block
    assert "On the notebook's sample: nothing to repair." in block


def test_the_rule_and_what_it_costs(results):
    assert cells(report.rule_table(results)) == [
        ["0.1", "1", "2", "0", "0 of 0", "2 of 3", "2 of 3"],
        ["0.5", "0", "1", "2", "2 of 2", "2 of 3", "3 of 3"],
    ]
    # Noise 0.1 repaired: mutual with 8 (80 of 800 edges), plane with 8, wrong edges left 0 and 2.
    assert cells(report.edges_table(results))[0] == ["0.1", "2", "80", "10.0%", "1 of 2", "1"]


def test_the_alarm(results):
    # Noise 0.1, the 12 graphs that the tool chooses from: 4 good ones, 8 bad ones.
    assert cells(report.alarm_table(results))[0] == ["0.1", "4 of 4", "6 of 8"]


def test_medians_of_counts_are_short():
    assert [report.short(x) for x in (0.0, 2.5, 9.0, 72.0, 233.5)] == ["0", "2.5", "9", "72", "234"]


# The README, --check and the messages.


def command(results, readme, *more):
    return report.main(["--results", str(results), "--readme", str(readme), *more])


@pytest.fixture
def readme(tmp_path):
    path = tmp_path / "README.md"
    marks = [f"## {name}\n\n<!-- results:{name} -->\n<!-- /results -->\n" for name in report.BLOCKS]
    path.write_text("Before.\n\n" + "\n".join(marks) + "\nAfter.\n", encoding="utf-8")
    return path


def test_the_blocks_are_filled_and_checked(results, readme, capsys):
    assert command(results, readme, "--check") == 1
    assert not (results / "summary.md").exists()  # --check writes nothing
    assert command(results, readme) == 0
    text = readme.read_text(encoding="utf-8")
    assert text.startswith("Before.\n") and text.endswith("\nAfter.\n")
    for name, (_, make) in report.BLOCKS.items():
        assert f"<!-- results:{name} -->\n{make(results)}<!-- /results -->" in text
    assert b"\r" not in (results / "summary.md").read_bytes()
    capsys.readouterr()
    assert command(results, readme, "--check") == 0
    assert capsys.readouterr().err == ""
    # One number of the README changed by hand, the summary is right.
    readme.write_text(text.replace("| 1 | 0 of 3 |", "| 1 | 3 of 3 |"), encoding="utf-8")
    assert command(results, readme, "--check") == 1
    assert "the README block one_edge." in capsys.readouterr().err
    readme.write_text(text, encoding="utf-8")
    (results / "summary.md").write_text("old\n", encoding="utf-8")
    assert command(results, readme, "--check") == 1
    assert "summary.md" in capsys.readouterr().err


def test_other_results_never_get_into_the_projects_readme(results):
    ours = report.PROJECT / "README.md"
    assert report.parse([]).readme == ours
    assert (
        report.parse(["--results", str(report.PROJECT / "tests" / ".." / "results")]).readme == ours
    )
    assert report.parse(["--results", str(results)]).readme is None
    before = ours.read_bytes()
    assert report.main(["--results", str(results)]) == 0
    assert ours.read_bytes() == before and (results / "summary.md").exists()


def test_a_missing_file_leaves_its_block_and_makes_the_rest(results, readme, capsys):
    (results / "size.csv").unlink()
    assert command(results, readme) == 1
    message = capsys.readouterr().err
    assert "size.csv is missing" in message and "run.py --only size" in message
    text = readme.read_text(encoding="utf-8")
    assert "<!-- results:size -->\n<!-- /results -->" in text
    assert "<!-- results:repair -->\n| Noise" in text
    summary = (results / "summary.md").read_text(encoding="utf-8")
    assert "## Size\n\nNot made" in summary and "## The repair, by noise\n\n| Noise" in summary
    assert command(results, readme, "--check") == 1


def test_wrong_columns_are_noticed(results, capsys):
    path = results / "luck.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("wrong,pieces", "pieces,wrong"))
    assert command(results, results / "none") == 1
    assert "luck.csv: the columns must be" in capsys.readouterr().err


def add_seed(results, file, old, new, noise=None):
    """Copy the lines of one seed under another seed, at every noise level or at one of them."""
    with open(results / file, newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    place = rows[0].index("seed")
    copies = [
        [*r[:place], new, *r[place + 1 :]]
        for r in rows[1:]
        if r[place] == old and noise in (None, r[rows[0].index("noise")])
    ]
    with open(results / file, "w", newline="", encoding="utf-8") as stream:
        csv.writer(stream, lineterminator="\n").writerows(rows + copies)


def test_tuning_rolls_are_never_counted(results):
    add_seed(results, "repair.csv", "1000", "2000")
    with pytest.raises(report.ReportError, match="tuning seeds"):
        report.repair_block(results)


def test_the_notebooks_roll_is_never_counted(results):
    before = report.repair_block(results)
    add_seed(results, "repair.csv", "1000", "42")
    assert report.repair_block(results) == before


def test_limits_on_test_seeds_are_refused(tmp_path, results):
    write(results, "limits", trust_rows())
    with pytest.raises(report.ReportError, match="tuning seeds"):
        report.limits_table(results)


@pytest.mark.parametrize(
    "text, message",
    [
        ("<!-- results:nothing -->\n<!-- /results -->\n", "unknown block in the README: nothing"),
        ("<!-- results:luck -->\n", "not closed"),
        ("<!-- results:luck -->\n<!-- results:size -->\n<!-- /results -->\n", "no end mark"),
    ],
)
def test_a_wrong_block_is_an_error(results, tmp_path, capsys, text, message):
    path = tmp_path / "README.md"
    path.write_text(text, encoding="utf-8")
    assert command(results, path) == 1
    assert message in capsys.readouterr().err
    assert path.read_text(encoding="utf-8") == text
    assert not (results / "summary.md").exists()


def test_the_package_limits_are_the_ones_the_full_tuning_data_give():
    folder = report.PROJECT / "results"
    path = folder / "limits.csv"
    setup = folder / "setup.json"
    if not path.exists() or json.loads(setup.read_text())["limits"]["quick"]:
        pytest.skip("the full results/limits.csv is not there")
    assert report.choose_limits(report.read(folder, "limits.csv")) == (report.FITS, report.THREAD)


# The figures.


@pytest.fixture(scope="module")
def drawable(tmp_path_factory):
    """The hand-made files, but with rolls and pictures that the figures can make again.

    A quick run has 250 points for a roll and 200 pictures. With seed 3000 the roll at noise 0.1
    is repaired, and the map of the pictures has these R2 (both measured with run.py --quick).
    Its usual map is bad with 5 neighbours too (map error 0.33).
    """
    folder = fill_folder(tmp_path_factory.mktemp("figures") / "results")
    for name, rows, place in (("repair", repair_rows(), 1), ("simple", simple_rows(250), 3)):
        rows = [
            [*row[:place], 3000 if row[place] == 1000 else row[place], *row[place + 1 :]]
            for row in rows
        ]
        write(folder, name, rows)
    pictures = shape_row("pictures", 0.0, 3000, None, None, True, True, "fits", 0.993655, 0.943189)
    write(folder, "shapes", [pictures])
    setup = {name: {"quick": True} for name in ("repair", "shapes", "simple")}
    (folder / "setup.json").write_text(json.dumps(setup), encoding="utf-8")
    return folder


NAMES = ["alarm", "luck", "one_edge", "pictures", "repair", "story"]


def check_text(figure):
    """No letter below 11 pixels at 800 wide, and no text in a data colour."""
    figure.canvas.draw()
    for text in figure.findobj(Text):
        if text.get_text() and text.get_visible():
            assert text.get_fontsize() >= 11 * figures.POINT, text.get_text()
            assert to_hex(text.get_color()) in (figures.TEXT, figures.MUTED), text.get_text()


def test_every_figure_is_written_readable_and_the_same_twice(drawable, monkeypatch):
    png, checked = figures.png, []

    def checked_png(figure):
        check_text(figure)  # here, so that no figure has to be made a third time
        checked.append(figure)
        return png(figure)

    monkeypatch.setattr(figures, "png", checked_png)
    assert figures.main(["--results", str(drawable)]) == 0
    assert len(checked) == len(NAMES)
    said = " ".join(text.get_text() for text in checked[-1].texts)
    assert "The tool says: this map can be trusted." in said  # the pictures of the house
    paths = sorted((drawable / "figures").iterdir())
    assert [path.stem for path in paths] == NAMES
    first = [path.read_bytes() for path in paths]
    for path in paths:
        with Image.open(path) as picture:
            assert picture.width == 1600 and set(picture.info) <= {"dpi"}
            assert len(picture.getcolors()) > 20
        assert path.stat().st_size <= 150_000, path.name
    monkeypatch.setattr(figures, "png", png)
    assert figures.main(["--results", str(drawable)]) == 0
    assert [path.read_bytes() for path in paths] == first


def test_a_missing_file_stops_its_figures_only(results, capsys):
    (results / "repair.csv").unlink()
    (results / "shapes.csv").unlink()
    assert figures.main(["--results", str(results)]) == 1
    assert "run.py --only repair" in capsys.readouterr().err
    assert sorted(p.stem for p in (results / "figures").iterdir()) == ["luck", "one_edge"]


def test_pictures_that_do_not_match_their_file_are_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(shapes, "QUICK_N", 60)  # any map will do: the file is wrong for it
    write(tmp_path, "shapes", [
        shape_row("pictures", 0.0, 3000, None, None, True, True, "fits", 0.5, 0.5)
    ])  # fmt: skip
    (tmp_path / "setup.json").write_text('{"shapes": {"quick": true}}', encoding="utf-8")
    with pytest.raises(report.ReportError, match="not what shapes.csv says"):
        figures.pictures_data(tmp_path)


def draw(make, folder):
    with style.context(["default", figures.STYLE]):
        figure = make(folder)
        figure.canvas.draw()
    return figure


def marks(figure):
    """{name: y values} of the lines that were given a name."""
    return {
        line.get_gid(): list(line.get_ydata())
        for axes in figure.axes
        for line in axes.lines
        if line.get_gid()
    }


def title(figure):
    return figure.texts[0].get_text()


def test_the_figures_show_the_right_numbers(results):
    one = draw(figures.one_edge_figure, results)
    assert marks(one)["median"] == pytest.approx([0.02, 0.3, 0.4])
    assert "from 0.02 to 0.30" in title(one)
    assert [text.get_text() for text in one.axes[0].texts][:3] == ["0.02", "0.30", "0.40"]

    noise = draw(figures.repair_figure, results)
    assert marks(noise) == {
        "notebook": [1, 1], "usual": [2, 1], "both": [1, 2], "tool": [2, 2], "hand": [2, 3],
    }  # fmt: skip
    assert "usual map 3 of 6, simple rule 3, this tool 4" in title(noise)

    bars = draw(figures.luck_figure, results)
    good, wrong = ({bar.get_gid(): bar.get_height() for bar in a.patches} for a in bars.axes)
    assert good == {"5": 2, "8": 2, "10": 1}
    assert wrong == {"5": 0, "8": 1, "10": 9}
    assert "8 neighbours, 2 of 3 rolls" in title(bars)

    alarm = draw(figures.alarm_figure, results)
    texts = [text.get_text() for axes in alarm.axes for text in axes.texts]
    # Both noise levels: 8 good maps, 3 of them above the limit, and 13 bad ones, 11 above.
    assert {"2 bad maps the misfit misses", "11 bad maps it flags"} <= set(texts)
    assert {"5 good maps it passes", "3 good maps it flags"} <= set(texts)
    assert "flags 11 of 13 bad maps and 3 of 8 good ones" in title(alarm)


def test_a_column_with_fewer_rolls_is_named(results):
    rows = [row for row in one_edge_rows() if (row[0], row[1]) != (1002, 2)]
    write(results, "one_edge", rows)
    note = draw(figures.one_edge_figure, results).texts[-1].get_text()
    assert note.startswith("Light dots: 3 test rolls (2 with 2 edges: not every roll has so many)")


def test_both_maps_of_the_story_have_the_same_scale():
    figure = figures.new_figure(472, "two maps")
    color = np.arange(50.0)
    small = np.column_stack([color, np.sin(color)])
    figures.draw_maps(figure, (("usual", 328), ("repaired", 560)), (small, 3 * small), color)
    for limits in ("get_xlim", "get_ylim"):
        one, other = (np.ptp(getattr(axes, limits)()) for axes in figure.axes)
        assert one == pytest.approx(other)
    # Both hold all of their map, and one unit is as long to the right as upwards.
    axes = figure.axes[1]
    assert np.ptp(axes.get_ylim()) >= np.ptp(3 * small[:, 0])
    assert np.ptp(axes.get_ylim()) / 300 == pytest.approx(np.ptp(axes.get_xlim()) / 220)


def test_the_story_takes_a_noisy_roll_first(results):
    # The usual map is bad with every setting, the repair is good: 1000 at noise 0.1, then 1002.
    assert list(figures.story_runs(results)) == [(0.1, 1000, 5), (0.5, 1002, 5)]
    # With a good usual map the first one has no story to tell. Column 10 is the map error.
    first = ("roll", 500, 0.1, 1000, "usual")
    rows = [(*r[:10], 0.09, *r[11:]) if r[:5] == first else r for r in simple_rows()]
    write(results, "simple", rows)
    assert list(figures.story_runs(results)) == [(0.5, 1002, 5)]


def test_the_small_pictures_do_not_overlap():
    places = np.random.default_rng(0).uniform(0, 600, size=(300, 2))
    chosen = places[figures.spread_out(places, 52)]
    assert 10 < len(chosen) <= 25
    steps = np.abs(chosen[:, None] - chosen[None]).max(axis=2)
    assert steps[~np.eye(len(chosen), dtype=bool)].min() >= 52
