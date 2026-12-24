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
import luck
import repair
import report
import run
import shapes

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
        graph(n, 1000, "plane", 8, 0.4, 0.3),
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
        # The opponents of the repair: 0.25, 0.03 and 0.09, then 0.55, 0.08 and 0.45.
        (0.1, 1000): ((1, 0.25, 0.02), (4, 0.40, 0.05), (9, 0.35, 0.06)),
        (0.1, 1001): ((0, 0.06, 0.003), (0, 0.03, 0.001), (8, 0.3, 0.1)),
        (0.1, 1002): ((0, 0.09, 0.004), (5, 0.60, 0.1), (9, 0.5, 0.2)),
        (0.5, 1000): ((2, 0.55, 0.05), (9, 0.6, 0.1), (20, 0.65, 0.3)),
        (0.5, 1001): ((3, 0.3, 0.02), (0, 0.08, 0.01), (20, 0.4, 0.2)),
        (0.5, 1002): ((3, 0.45, 0.04), (9, 0.5, 0.2), (20, 0.02, 0.3)),
    }
    return [
        (noise, seed, k, wrong, 1, error, misfit)
        for (noise, seed), lines in cases.items()
        for k, (wrong, error, misfit) in zip((5, 8, 10), lines)
    ]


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
        answer = "repaired" if seed == 1002 else "no map"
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
    block = report.luck_block(results)  # only the notebook's noise, 0.03
    assert cells(block) == [
        ["5", "0", "2 of 3", "0.060", "not good (0.200)"],
        ["8", "1", "2 of 3", "0.050", "good (0.028)"],
        ["10", "9", "1 of 3", "0.480", "not good (0.370)"],
        ["The best for each roll, chosen with the truth", "1", "3 of 3", "0.050", "good (0.028)"],
        ["The best for each roll, chosen by the misfit", "0", "3 of 3", "0.050", "good (0.028)"],
    ]
    assert "on 3 test rolls (500 points, noise 0.03)" in block


def test_the_usual_map_really_gets_ten_settings():
    assert len(luck.KS) == 10 and "ten settings" in report.ROLES["usual"]
    assert set(repair.NOISES) < set(luck.noises(False))
    assert set(repair.QUICK_NOISES) < set(luck.noises(True))


def test_repair(results):
    block = report.repair_block(results)
    assert cells(block) == [
        ["0.1", "1 (0.400)", "2 (0.090)", "2 (0.050)", "3, 1 wrong", "2 (0.040)"],
        ["0.5", "1 (0.500)", "1 (0.450)", "2 (0.080)", "1, 0 wrong", "3 (0.020)"],
    ]
    assert "Good maps of 3 test rolls" in block and "5 to 10 neighbours" in block
    half = report.middle_half(results)
    assert cells(half)[0][1] == "0.400 (0.215 to 0.500)"
    assert "wrong edges again (noise 0.1: 1 of 3 rolls, median 3 in each of these)" in half


def test_a_roll_without_its_usual_map_is_an_error(results):
    add_seed(results, "repair.csv", "1000", "1003")
    with pytest.raises(report.ReportError, match="luck.csv lacks seed 1003"):
        report.repair_block(results)


def test_every_noise_level_needs_the_same_rolls(results):
    add_seed(results, "luck.csv", "1000", "1003")
    add_seed(results, "repair.csv", "1000", "1003", noise="0.100000")
    with pytest.raises(report.ReportError, match=r"same number of rolls everywhere: \[3, 4\]"):
        report.repair_block(results)


def test_ways(results):
    block = report.ways_block(results)
    assert "| This tool on the same rolls as cutting |" in block
    assert cells(block) == [
        ["0.1", "2 of 3", "2 of 3", "2 of 3", "2 of 2", "2 of 2"],
        ["0.5", "1 of 3", "0 of 3", "1 of 3", "0 of 2", "0 of 2"],
    ]
    assert "plane check: 1 of 3" in block and "this tool (both): 1 of 4" in block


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
        ["250", "0.3", "3 of 3", "2, 0 wrong", "0.050", "0.020", "2.0"],
        ["500", "1", "0 of 1", "0, 0 wrong", "0.600", "0.020", "4.0"],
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
    assert "repaired: 1 of 3" in block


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
    (results / "summary.md").write_text("old\n", encoding="utf-8")
    assert command(results, readme, "--check") == 1
    assert "summary.md" in capsys.readouterr().err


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
    for name, rows in (("repair", repair_rows()), ("luck", luck_rows())):
        rows = [[row[0], 3000 if row[1] == 1000 else row[1], *row[2:]] for row in rows]
        write(folder, name, rows)
    pictures = shape_row("pictures", 0.0, 3000, None, None, True, True, "fits", 0.993655, 0.943189)
    write(folder, "shapes", [pictures])
    setup = {name: {"quick": True} for name in ("repair", "shapes")}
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

    noise = draw(figures.repair_figure, results)
    assert marks(noise) == {"notebook": [1, 1], "usual": [2, 1], "tool": [2, 2], "hand": [2, 3]}
    assert "this tool 4 of 6, the usual map 3" in title(noise)

    bars = draw(figures.luck_figure, results)
    good, wrong = ({bar.get_gid(): bar.get_height() for bar in a.patches} for a in bars.axes)
    assert good == {"5": 2, "8": 2, "10": 1}
    assert wrong == {"5": 0, "8": 1, "10": 9}
    assert "8 neighbours, 2 of 3 rolls" in title(bars)

    alarm = draw(figures.alarm_figure, results)
    texts = [text.get_text() for axes in alarm.axes for text in axes.texts]
    # Both noise levels: 7 good maps, 2 of them above the limit, and 14 bad ones, 12 above.
    assert "2 bad maps the misfit misses" in texts and "12 bad maps it flags" in texts
    assert "flags 12 of 14 bad maps and 2 of 7 good ones" in title(alarm)


def test_the_story_takes_a_noisy_roll_first(results):
    # The usual map is bad with every setting, the repair is good: 1000 at noise 0.1, then 1002.
    assert list(figures.story_runs(results)) == [(0.1, 1000, 5), (0.5, 1002, 5)]


def test_the_small_pictures_do_not_overlap():
    places = np.random.default_rng(0).uniform(0, 600, size=(300, 2))
    chosen = places[figures.spread_out(places, 52)]
    assert 10 < len(chosen) <= 25
    steps = np.abs(chosen[:, None] - chosen[None]).max(axis=2)
    assert steps[~np.eye(len(chosen), dtype=bool)].min() >= 52
