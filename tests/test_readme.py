"""The README against results/ and the code: a changed result, setting or typing mistake fails.

A claim is a sentence of the README with {} where its numbers belong, followed by those numbers,
worked out here. What the words say is asserted beside it.
"""

import inspect
import json
import platform
import re
import shlex
from functools import cache
from pathlib import Path

import numpy as np
import pytest

import digits
import limits
import luck
import methods
import one_edge
import repair
import report
import simple
import size
from common import N, make, measure, without_wrong
from report import LITTLE_NOISE
from unroll import cli
from unroll.graph import distances
from unroll.repair import FITS, KS, LIMITS, THREAD
from unroll.shapes import SHAPES, hole_of_window, spiral_length
from unroll.table import FEWEST_ROWS

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
README = (ROOT / "README.md").read_text(encoding="utf-8")
FOLDED = " ".join(README.split())
SETUP = json.loads((RESULTS / "setup.json").read_text(encoding="utf-8"))
WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()
GRAPHS = len(KS) * (2 + len(LIMITS))


def source(file):
    return (ROOT / file).read_text(encoding="utf-8")


@cache
def rows_of(file):
    return report.test_rows(RESULTS, file)


@cache
def repair_runs():
    return report.repair_runs(RESULTS)


@cache
def every_run(file):
    """The runs of limits.csv or trust.csv."""
    return limits.runs_of(report.read(RESULTS, file))


def errors(role, noises):
    return [e for noise in noises for e in report.errors(repair_runs()[noise], role).values()]


def good(found):
    return sum(map(report.is_good, found))


def with_added(number):
    return [r for r in rows_of("one_edge.csv") if r["added"] == number]


def median(rows, field):
    return float(np.median([row[field] for row in rows]))


def percent(share):
    return f"{100 * share:.0f}"


@cache
def nearest(name="roll"):
    """The median distance from a dot to its nearest neighbour, on shapes without noise."""
    found = [distances(make(name, N, 0, seed).points) for seed in range(1000, 1010)]
    return float(np.median([np.sort(D, axis=1)[:, 1] for D in found]))


def layers(name, noise, n=N, shapes=10):
    """How close two layers come: the closest dots with a long way between them, median shape."""
    found = []
    for seed in range(1000, 1000 + shapes):
        sheet = make(name, n, noise, seed)
        found.append(distances(sheet.points)[sheet.ways > 12].min())
    return float(np.median(found))


def neighbours(k):
    """The test rolls at the notebook's noise with the usual graph of k neighbours."""
    rolls, _ = report.luck_rows(RESULTS)
    return [row for rows in rolls.values() for row in rows if row["k"] == k]


def trusted(file, thread=THREAD):
    """(right, wrong): how many maps the rule trusts, with this limit on the busiest edge."""
    chosen = [limits.decide(run, FITS, thread) for run in every_run(file)]
    kept = [row for row, answer in chosen if answer != "no map"]
    right = sum(map(limits.is_right, kept))
    return right, len(kept) - right


def with_points(n, graph="chosen"):
    """The graphs of rolls of n points with little noise: this tool's, or the "plain" ones."""
    return [
        r
        for r in rows_of("size.csv")
        if r["graph"] == graph and r["n"] == n and r["noise"] == min(size.NOISES)
    ]


@cache
def rolls_of(way, most=np.inf):
    """[(map, trusted)] of one way on the rolls of the repair, up to the noise `most`."""
    found = report.way_on_rolls(RESULTS, way).items()
    return [pair for noise, pairs in found if noise <= most for pair in pairs]


def right_maps(way, name):
    """How many maps of one shape in the new data are trusted and right."""
    pairs = [
        (row, kept) for row, kept in report.way_on_new_data(RESULTS, way) if row["shape"] == name
    ]
    return report.right_and_wrong(pairs)[0]


def shape(name, noise=0.1):
    """(usual, chosen) for every test seed of one shape."""
    return report.usual_and_chosen(report.shape_runs(RESULTS)[name, noise])


# fmt: off
# The claims, in the order of the README.


def opening():
    yield "Take a long strip of paper with {} dots on it", N
    before, after = with_added(0), with_added(1)
    edges = f"{round(median(after, 'edges'), -2):,.0f}"
    yield "One is enough, among {} right ones.", edges
    assert good(r["map_error"] for r in before) == len(before) == len(after)
    assert good(r["map_error"] for r in after) == 0 and one_edge.NOISE < min(size.NOISES)
    yield ("I took {} rolls with very little noise, removed every wrong edge from their graphs "
           "with the truth at hand, and put a single one back. Not one good map was left",
           len(after))
    assert abs(median(after, "share_of_pairs") - 0.25) < 0.01
    yield ("A quarter of all pairs of dots now have their way through this edge. The distances on "
           "the map were {}% off before. Now they are {}% off.",
           percent(median(before, "map_error")), percent(median(after, "map_error")))
    maps = [r for here in repair_runs().values() for rows in here.values() for r in rows
            if report.is_candidate(r)]
    loud = {fine: [r["misfit"] > FITS for r in maps if report.is_good(r["map_error"]) == fine]
            for fine in (True, False)}
    yield ("On {} maps this alarm found {} of the {} bad ones, and it also rang for {} of the {} "
           "good ones.", f"{len(maps):,}", f"{sum(loud[False]):,}", f"{len(loud[False]):,}",
           sum(loud[True]), f"{len(loud[True]):,}")
    little = [noise for noise in repair_runs() if noise <= LITTLE_NOISE]
    usual, tool = (errors(role, little) for role in ("usual", "tool"))
    rule = [row["map_error"] for row, _ in rolls_of("both", LITTLE_NOISE)]
    assert good(tool) == len(tool) == len(rule)
    yield ("On {} rolls with little noise the usual method gave {} good maps, although it got {} "
           "settings for each roll and kept the map with the smallest misfit. With the repair all "
           "{} are good, and their distances are {}% off instead of {}%.",
           len(usual), good(usual), len(simple.KS), len(tool), percent(np.median(tool)),
           percent(np.median(usual)))
    yield ("join {} dots only if both choose each other. With the same {} settings it also gives "
           "{} good maps, {}% off.", WORDS[2], len(simple.KS), good(rule), percent(np.median(rule)))
    flat = [r for r in every_run("trust.csv") if r[0]["shape"] in report.NO_SHEET]
    assert all(limits.decide(rows)[1] == "no map" for rows in flat)
    right, wrong = trusted("trust.csv")
    yield ("I tried it on {} new data sets. It refused all {} bowls and tubes, which cannot be "
           "laid flat without cutting or stretching them. It trusted {} maps, and {} of them were "
           "wrong.",
           f"{len(every_run('trust.csv')):,}", f"{len(flat):,}", right + wrong, wrong)
    _, own = report.luck_rows(RESULTS)
    assert min(r["map_error"] for r in own) < 0.03  # "nearly perfect"
    others = neighbours(report.NOTEBOOK_K)
    yield ("On {} other rolls the same setting gave {} good maps.",
           len(others), good(r["map_error"] for r in others))
    assert sum(r["wrong"] > 0 for r in others) > len(others) / 2
    yield ("The page starts with a roll that has no wrong edge. Most rolls do have some:",)


def how_it_works():
    yield "joined to its nearest neighbours, {} for example.", report.NOTEBOOK_K
    versions = GRAPHS // len(KS)
    yield ("It makes {} graphs, with {}, {} and {} neighbours in {} versions each:",
           GRAPHS, *KS, WORDS[versions])
    yield "*plane check*, in {} strengths:", WORDS[len(LIMITS)]
    yield "leaves this local plane by more than {}, {} or {} degrees goes.", *LIMITS
    yield ("The numbers {}, {} and {} and the {} angles come from small trials",
           *KS, WORDS[len(LIMITS)])
    yield ("A map is trusted if its misfit is at most {}, if its graph held together without extra "
           "edges, and if no single edge carries more than {}% of all ways.", FITS, percent(THREAD))
    assert limits.choose_limits(report.read(RESULTS, "limits.csv")) == (FITS, THREAD)
    one_in = re.search(r"wrong \* (\d+) <= right \+ wrong", inspect.getsource(limits))[1]
    yield ("I chose the {} limits on {} data sets that are not used for the results: they trust as "
           "many right maps as possible, with at most {} wrong one in {}.",
           WORDS[2], f"{len(every_run('limits.csv')):,}", 1, one_in)


def first_results():
    yield ("after the best change of scale: {} means {}% off, and large gaps count more than "
           "small ones. A map is good up to {}.", 0.02, percent(0.02), report.GOOD)
    yield ("the nearest neighbour of a dot is about {} away, the next layer of the roll about {}.",
           f"{nearest():.1f}", round(2 * np.pi))  # one turn of the roll is 2 pi further out
    rolls = {a: len(with_added(a)) for a in one_edge.ADDED}
    assert rolls[1] == rolls[2] == len(with_added(0))
    yield ("![Map error of {} rolls with {}, {} and {} wrong edges, {} with {} and {} with {}]",
           rolls[1], 0, 1, 2, rolls[4], 4, rolls[8], 8)
    after = with_added(1)
    yield ("A usual graph with {} or {} neighbours makes them by itself.",
           *sorted({r["from_k"] for r in after}))
    length = f"{median(after, 'length'):.1f}"
    assert sum(r["length"] < float(length) for r in after) >= len(after) / 2
    assert abs(float(length) - 2 * np.pi) < 0.2
    yield ("half of them are shorter than {}, which is about the gap between {} layers.",
           length, WORDS[2])
    times = np.median([r["true_way"] / r["length"] for r in after])
    yield "But the true way between their ends is {} times as long.", WORDS[round(times)]
    steps = [median(with_added(a), "map_error") for a in (0, 1, 2, 4, 8)]
    assert steps == sorted(steps) and steps[1] - steps[0] > steps[-1] - steps[1]
    yield ("More wrong edges make the map a little worse. Most of the damage is done by the first "
           "one.",)
    rolls = sum(map(len, repair_runs().values()))
    yield "Every dot is one map: the {} graphs of {} rolls,", GRAPHS, rolls


def the_repair():
    sheet = make("roll", N, 0.1, 1000)
    D, T = distances(sheet.points), sheet.ways
    detours, left = [], []  # without any wrong edge: too long, and what a new scale leaves
    for k in (5, KS[-1]):
        W = measure(D, k, "truth", *without_wrong(D, T, k)).W
        detours.append(np.median(W[T > 20] / T[T > 20]))
        scaled = W * (W.ravel() @ T.ravel()) / (W.ravel() @ W.ravel())
        left.append(np.linalg.norm(scaled - T) / np.linalg.norm(T))
    assert detours[0] > 1.02 and detours[0] - 1 > 3 * (detours[1] - 1)
    assert left[0] > 3 * left[1]
    yield ("Few neighbours avoid wrong edges, but then the ways zigzag from point to point and get "
           "too long, some more than others. A change of scale cannot repair that.",)
    yield "The repair can start from {} neighbours and take out what leaves the sheet.", KS[-1]
    for noise in (x for x in repair_runs() if x <= LITTLE_NOISE):
        assert np.median(errors("tool", [noise])) - np.median(errors("hand", [noise])) < 0.002
    yield ("Up to a noise of {} the repaired maps are as good as if I had removed the wrong edges "
           "by hand, knowing the truth.", LITTLE_NOISE)
    strong = repair_runs()[0.5]
    refused = [run for run in strong.values() if report.roles(run)["tool"]["answer"] == "no map"]
    had = sum(any(report.is_candidate(r) and report.is_good(r["map_error"]) for r in run)
              for run in refused)
    yield ("At {} the program refuses {} of {} rolls, although one of its {} maps was good on {} "
           "of them.", 0.5, len(refused), len(strong), GRAPHS, had)
    strongest = [report.roles(run) for run in repair_runs()[1].values()]
    assert all(run["tool"]["answer"] == "no map" for run in strongest)
    wrong = np.median([run["notebook"]["wrong_left"] for run in strongest])
    yield ("At {} the noise brings the layers of a typical roll as close as {} to each other, a "
           "usual graph with {} neighbours has about {} wrong edges, and the program refuses every "
           "roll.", 1, f"{layers('roll', 1, shapes=len(strongest)):.1f}", report.NOTEBOOK_K,
           f"{round(wrong, -1):.0f}")
    fixed = [report.roles(run)["both"] for run in strong.values()]
    yield ("always {} neighbours, and both ends must choose. At a noise of {} it gives more good "
           "maps than my program, {} to {}.", report.NOTEBOOK_K, 0.5,
           good(r["map_error"] for r in fixed), good(errors("tool", [0.5])))
    fixed = [report.roles(run)["both"] for here in repair_runs().values() for run in here.values()]
    fine = [r for r in fixed if report.is_good(r["map_error"])]
    assert abs(sum(r["trusted"] for r in fine) / len(fine) - 0.5) < 0.02
    yield ("But its distances are {}% off, and only about half of its good maps can be shown to be "
           "good with my limits.", percent(median(fixed[:4 * len(strong)], "map_error")))


def something_simpler():
    yield ("Keep an edge only if both ends choose each other, try {} numbers of neighbours, and "
           "take the map with the smallest misfit.", len(simple.KS))
    rolls = [report.right_and_wrong(rolls_of(way)) for way in ("both", "tool")]
    assert [wrong for _, wrong in rolls] == [0, 0] and abs(rolls[0][0] - rolls[1][0]) < 5
    yield ("With the same limits for trust this gives as many good maps of rolls as my program: {} "
           "and {} of {}.", rolls[0][0], rolls[1][0], len(rolls_of("both")))
    new = [report.right_and_wrong(report.way_on_new_data(RESULTS, way)) for way in ("both", "tool")]
    yield ("On the new data it finds {} right maps and my program {}. It trusts {} wrong ones "
           "there, and my program {}.", new[0][0], new[1][0], new[0][1], new[1][1])
    windows = [run for run in every_run("trust.csv") if run[0]["shape"] == "window"]
    yield ("Among the new data are {} rolls with a window cut into the paper. My program found a "
           "right map for {} of them and the simple rule for {}. On the S-curve the simple rule "
           "was ahead, {} to {}.", len(windows), right_maps("tool", "window"),
           right_maps("both", "window"), right_maps("both", "s"), right_maps("tool", "s"))
    off = [100 * np.median([row["map_error"] for row, _ in rolls_of(way, LITTLE_NOISE)])
           for way in ("tool", "both")]
    yield ("My maps of rolls are also a little more exact, {}% off instead of {}%.",
           *(f"{share:.1f}" for share in off))
    cut = report.way_on_rolls(RESULTS, "cut")
    yield ("so I tried it on {} rolls only, with at most {} cuts for each graph.",
           *{len(pairs) for pairs in cut.values()}, repair.MOST_CUTS)
    wrong = [row["wrong_left"] for noise in cut if noise > LITTLE_NOISE
             for run in list(repair_runs()[noise].values())[:repair.CUT_ROLLS] for row in run
             if row["repair"] == "plain" and row["k"] in repair.CUT_KS]
    assert sum(number > repair.MOST_CUTS for number in wrong) > len(wrong) / 2
    yield ("With strong noise many graphs have more wrong edges than that.",)


def trust():
    runs = every_run("trust.csv")
    keys = [{run[0][field] for run in runs} for field in ("shape", "n", "noise")]
    same = sum(run[0]["shape"] == "roll" and run[0]["n"] == N for run in runs)
    assert keys[2] < set(repair.NOISES)  # so these rolls are those of the repair table
    yield ("The {} new data sets are {} shapes with {} to {} points and {} levels of noise. Their "
           "random numbers were not used to choose the limits ({} of the rolls are also in the "
           "repair table).", f"{len(runs):,}", WORDS[len(keys[0])], min(keys[1]), max(keys[1]),
           WORDS[len(keys[2])], same)
    right, wrong = trusted("trust.csv")
    possible = sum(int(run[0]["right_maps"]) > 0 for run in runs)
    bad = [row for row, answer in map(limits.decide, runs)
           if answer != "no map" and not limits.is_right(row)]
    aim = re.search(r"wrong \* (\d+) <= right \+ wrong", inspect.getsource(limits))[1]
    yield ("one of its {} maps was right in {} runs, and it trusted a right one in {}. It also "
           "trusted {} wrong ones, all with {} points or fewer. That is {} in {} and not the {} in "
           "{} that I aimed for, but {} cases are too few to know the true share well.",
           GRAPHS, possible, right, wrong, max(row["n"] for row in bad),
           1, round((right + wrong) / wrong), 1, aim, wrong)
    tuned, new = ((trusted(file, 1.0), trusted(file)) for file in ("limits.csv", "trust.csv"))
    yield ("One of my {} limits is not proven. On the data where I chose it, \"no edge with "
           "more than {}% of all ways\" cut the wrong maps from {} to {}. On the new data they "
           "went up from {} to {}, and {} right maps were lost.",
           WORDS[2], percent(THREAD), tuned[0][1], tuned[1][1],
           new[0][1], new[1][1], new[0][0] - new[1][0])
    assert all(row["repair"] != "plain" for row in bad)
    yield ("When a limit refuses one graph, the program takes another, and that one can be wrong.",)


def shapes_and_methods():
    surfaces = [name for name, _ in report.shape_runs(RESULTS) if name != "pictures"]
    for name in surfaces:
        for usual, chosen in shape(name):
            assert chosen["way_error"] - usual["way_error"] <= report.SAME
            assert chosen["answer"] == "no map" or not report.is_wrong_map(name, chosen)
    yield ("On these {} surfaces no graph got worse, and no wrong map was trusted.",
           sum(len(shape(name)) for name in surfaces))
    assert all(chosen["answer"] == "fits" for _, chosen in shape("s"))
    # The roll and the S-curve: the gap between layers, the size of the sheet, the dots on it.
    assert abs(layers("roll", 0, 1500) - layers("s", 0, 1500)) < 0.3
    sheets = [np.prod(np.ptp(make(name, 5000, 0, 1).flat, axis=0)) for name in ("roll", "s")]
    assert abs(sheets[1] / sheets[0] - 0.25) < 0.01
    assert 1.8 < nearest("roll") / nearest("s") < 2.2
    few = [run for run in every_run("trust.csv")
           if (run[0]["shape"], run[0]["n"], run[0]["noise"]) == ("s", 100, 0.1)]
    yield ("The S-curve needs no repair here. Its layers are as close as those of the roll, but "
           "its sheet is only a quarter as large, so the points lie about twice as close "
           "together. With {} points instead of {} it does need a repair, in {} of {} runs.",
           100, N, sum(limits.decide(run)[1] == "repaired" for run in few), len(few))
    window = shape("window")
    yield ("It still got a good map {} of {} times.",
           good(chosen["map_error"] for _, chosen in window), len(window))
    house = SHAPES["pictures"](3, 0, np.random.RandomState(0))
    pixels = house.points.shape[1]
    yield ("The pictures have {} pixels each, so every picture is a point in a space of {} "
           "dimensions. But only {} things differ between them:",
           pixels, pixels, WORDS[house.hidden.shape[1]])
    clean, noisy = ([chosen for _, chosen in shape("pictures", x)] for x in (0, 0.05))
    refused = [row for row in noisy if row["answer"] == "no map"]
    for rows in (clean, refused):  # "the map shows both", "can still be read"
        assert median(rows, "r2_turn") > 0.9 and median(rows, "r2_tilt") > 0.9
    yield ("With a little noise on every pixel the program refuses {} of {} maps, although both "
           "angles can still be read from them.", len(refused), len(noisy))
    maps = report.methods_by_noise(RESULTS)[luck.NOTEBOOK_NOISE]
    best = {name: list(report.best_rows(maps[name]).values()) for name in ("t-SNE", "UMAP")}
    assert all(median(rows, "trust") > 0.99 for rows in best.values())
    yield ("But the distances on their maps are {}% and {}% off.",
           *(percent(median(rows, "map_error")) for rows in best.values()))
    assert "Trustworthiness@10 (↑) and Continuity@10 (↑)" in source(
        "notebooks/original_notebook.ipynb")


def size_and_digits():
    little, strong = size.NOISES
    here = [r for r in rows_of("size.csv") if r["graph"] == "chosen"]
    assert {r["answer"] for r in here if r["noise"] == strong} == {"no map"}
    by_size = {n: with_points(n) for n in size.SIZES}
    few, enough = by_size[250], by_size[500]
    kept = [r for r in few if r["answer"] != "no map"]
    assert good(r["map_error"] for r in enough) == len(enough)
    yield ("With noise {} more points help a lot. With {} points the program refuses {} of {} "
           "rolls, and {} of the {} maps that it trusts is wrong. With {} points all {} maps are "
           "good.", f"{little:g}", 250, len(few) - len(kept), len(few),
           WORDS[len(kept) - good(r["map_error"] for r in kept)], len(kept), 500, len(enough))
    usual = {n: with_points(n, "plain") for n in size.SIZES}
    maps = {n: good(r["map_error"] for r in rows) for n, rows in usual.items()}
    assert len(usual[500]) == len(usual[1000])
    yield ("with the best of {}, {} and {} neighbours it gives {} good maps of {} with {} points, "
           "{} with {} and {} of {} with {}. Then nothing is left to repair.",
           *KS, maps[500], len(usual[500]), 500, maps[1000], f"{1000:,}", maps[2000],
           len(usual[2000]), f"{2000:,}")
    assert {r["answer"] for r in by_size[2000]} == {"fits"}
    yield ("With noise {} more points do not help: the answer is \"no map\" for every roll, even "
           "with {} points.", f"{strong:g}", f"{max(size.SIZES):,}")
    seconds = [median(rows, "seconds") for rows in by_size.values()]
    steps = [round(after / before) for before, after in zip(seconds, seconds[1:], strict=False)]
    assert len(set(steps)) == 1
    yield "Twice as many points take about {} times as long.", WORDS[steps[0]]
    others, own = report.digits_rows(RESULTS)
    samples = {r["seed"] for r in others + own}
    assert {r["answer"] for r in others + own} == {"no map"}
    pixels = digits.load_digits().data.shape[1]
    yield ("The second data set of my notebook: {} handwritten digits, {} pixels each. For all {} "
           "samples that I tried, the answer is \"no map can be trusted\".",
           f"{digits.N:,}", pixels, len(samples))
    flat, more = (median([r for r in others if r["dims"] == d], "misfit") for d in (2, digits.DIMS))
    yield ("The misfit of the flat map is about {} times the limit, and with {} dimensions instead "
           "of {} it is still {} times the limit.",
           f"{round(flat / FITS, -1):.0f}", digits.DIMS, 2, round(more / FITS))
    yield ("The correlation between the ways and the distances on the map is only {}, so a "
           "distance between {} digits is a rough one there.", f"{np.sqrt(1 - flat):.1f}", WORDS[2])


def use_and_notebook():
    python = re.search(r'requires-python = ">=([\d.]+)"', source("pyproject.toml"))[1]
    yield "Python {} or newer.", python
    points = {run[0]["n"] for run in every_run("limits.csv")}
    yield ("at least {} rows (the limits were tested from {} points on).", FEWEST_ROWS, min(points))
    sample = cli._file_parser().parse_args(["points.csv"]).sample
    yield "From a long file it draws {} rows,", f"{sample:,}"
    yield "The notebook compared {} methods on one roll", WORDS[len(methods.SETTINGS)]
    _, own = report.luck_rows(RESULTS)
    first_wrong = min(r["k"] for r in own if r["wrong"] > 0)
    text = source("notebooks/original_notebook.ipynb")
    says = int(re.search(r"from k = (\d+) upwards the graph contains short-circuit edges", text)[1])
    assert report.NOTEBOOK_K < first_wrong <= says
    others = neighbours(report.NOTEBOOK_K)
    yield ("With {} neighbours its roll had no wrong edge, and the notebook says that they appear "
           "from {} neighbours on. On {} of {} other rolls they are there at {}.",
           report.NOTEBOOK_K, says, sum(r["wrong"] > 0 for r in others), len(others),
           report.NOTEBOOK_K)
    rolls, _ = report.luck_rows(RESULTS)
    by = {f: good(r["map_error"] for r in report.chosen_k(rolls, f).values())
          for f in ("misfit", "map_error")}
    assert by["misfit"] == by["map_error"]
    yield ("The misfit does the job without it: at the noise of the notebook ({}) it gives {} "
           "good maps of {} rolls, the same number as with the truth.",
           luck.NOTEBOOK_NOISE, by["misfit"], len(rolls))
    yield ("![Good maps and wrong edges for {} to {} neighbours on {} rolls]",
           min(luck.KS), max(luck.KS), len(rolls))
    yield "| The {} graphs, the choice, and when to trust a map |", GRAPHS


def ending():
    seconds = sum(entry["seconds"] for entry in SETUP.values())
    # setup.json counts threads; this processor has two for each core.
    yield ("To run the experiments again (about {} hours on my {}-core laptop):",
           WORDS[round(seconds / 3600)], SETUP["repair"]["cores"] // 2)
    yield ("{} right edges did not help against one wrong one.",
           f"{round(median(with_added(1), 'edges'), -2):,.0f}")
    yield "I built {} graphs. An independent check then tried", GRAPHS
    noise = 0.1
    offered = [min((r for r in run if r["repair"] == "plain"), key=lambda r: r["misfit"])
               for run in repair_runs()[noise].values()]
    yield ("My first comparison offered the usual method {} settings, all with too many "
           "neighbours. It got {} good maps where {} settings give it {}.", WORDS[len(KS)],
           good(r["map_error"] for r in offered), len(simple.KS), good(errors("usual", [noise])))
    yield ("One of my {} limits looked useful until I tried it on new data.", WORDS[2])
    low, high = hole_of_window()
    paper = (spiral_length(4.5 * np.pi) - spiral_length(1.5 * np.pi)) * 21
    assert abs(np.prod(high - low) / paper - 1 / 9) < 1e-9
    yield ("The window above is one ninth of the sheet.",)
    # tests/test_cli.py has such a strip.
    yield "so one edge there can carry more than {}% of them.", percent(THREAD)
    runs = every_run("limits.csv")
    points = {run[0]["n"] for run in runs}
    yield ("The limits come from {} made-up shapes with {} to {} points.",
           WORDS[len({run[0]["shape"] for run in runs})], min(points), max(points))
    most = max(size.SIZES)
    yield ("Time and memory grow fast: {} points take {} seconds.",
           f"{most:,}", f"{median(with_points(most), 'seconds'):.0f}")
    right, wrong = trusted("trust.csv")
    yield "It happened {} times in {}.", wrong, right + wrong
# fmt: on


CLAIMS = (
    opening,
    how_it_works,
    first_results,
    the_repair,
    something_simpler,
    trust,
    shapes_and_methods,
    size_and_digits,
    use_and_notebook,
    ending,
)

# Sentences with a number in them that no result could prove wrong: {sentence: reason}.
UNCHECKED = {
    "The program calculates 1 − r² between the two, the *misfit*. Here r is the correlation: it is "
    "1 when": "the definition; test_maps.py checks it",
    "So the misfit is 0 when ways and map agree": "the definition",
    "has been known since 2002": "the year of a paper in the references",
    "(CC BY 4.0)": "the name of a licence",
    "half": "a word",
}


@cache
def claimed(part):
    """(sentence as written in the code, sentence with its numbers) for every claim of a part."""
    return [(sentence, sentence.format(*values)) for sentence, *values in part()]


@pytest.mark.parametrize("part", CLAIMS, ids=lambda part: part.__name__)
def test_claims(part):
    for template, sentence in claimed(part):
        assert not re.search(r"\d", template.replace("{}", "")), (
            f"a number not computed: {template}"
        )
        assert sentence in FOLDED


def prose():
    """The README's own words: no result or code blocks, code, links, citations or references."""
    text = re.sub(r"<!-- results:.*?<!-- /results -->", " ", README, flags=re.DOTALL)
    text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
    text = re.sub(r"^## References$.*?(?=^The digits are)", " ", text, flags=re.DOTALL | re.M)
    text = re.sub(r"`[^`]*`", lambda code: re.sub(r"\d", " ", code[0]), text)
    text = re.sub(r"!?\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\((?:[A-Z][^()]*\s)?\d{4}\)", " ", text)
    text = re.sub(r"^\d\. ", "", text, flags=re.MULTILINE)  # the numbers of a list
    return " ".join(text.split())


def test_every_number_in_the_text_is_claimed():
    """ "One" is mostly a plain word in this README, so it does not count as a number here."""
    text = prose()
    sentences = [sentence for part in CLAIMS for _, sentence in claimed(part)] + list(UNCHECKED)
    sentences = [" ".join(re.sub(r"`[^`]*`", "", s).split()) for s in sentences]
    spans = [m.span() for s in sentences for m in re.finditer(re.escape(s), text)]
    words = "|".join([*WORDS[2:], "half", "quarter", "third", "ninth", "twice"])
    loose = [
        text[max(m.start() - 60, 0) : m.end() + 30]
        for m in re.finditer(rf"\d(?:[\d,.]*\d)?|\b(?:{words})\b", text, re.IGNORECASE)
        if not any(a <= m.start() and m.end() <= b for a, b in spans)
    ]
    assert not loose


def test_tables_and_summary_are_what_the_csv_files_give():
    assert report.main(["--check"]) == 0


def masked(text):
    """The sample output without what another machine may round differently."""
    return re.sub(r"\d+(?:[.,]\d+)*", "N", text)


def test_the_sample_output(capsys):
    shown = re.search(r"demo roll --seed 1` prints:\n\n```\n(.*?)```", README, re.DOTALL)[1]
    assert cli.main(["demo", "roll", "--seed", "1"]) == 0
    printed = capsys.readouterr().out
    here = (platform.system(), np.__version__, platform.processor())
    if here == tuple(SETUP["repair"][key] for key in ("system", "numpy", "processor")):
        assert printed == shown
    else:
        assert masked(printed) == masked(shown)


def test_the_commands_exist():
    blocks = re.findall(r"```bash\n(.*?)```", README, re.DOTALL)
    lines = [line for block in blocks for line in block.splitlines() if line.strip()]
    assert len(lines) > 6
    for line in lines:
        command, _, comment = line.partition("#")
        words = shlex.split(command)
        if words[0] == "unroll":
            demo = words[1] == "demo"
            parser = cli._demo_parser() if demo else cli._file_parser()
            parser.parse_args(words[2:] if demo else words[1:])
            named = set(re.findall(r"\w+", comment.replace("or ", "")))
            assert not demo or {words[2], *named} == set(SHAPES)
        elif words[0] == "python":
            code = source(words[1])
            for option in re.findall(r"--[\w-]+", command + comment):
                assert f'"{option}"' in code, option
        elif words[0] == "node":
            assert words[1] == "--test" and all((ROOT / file).is_file() for file in words[2:])
        else:
            installs = (["pip", "install", "-e", name] for name in (".", ".[dev,experiments]"))
            assert words == ["pytest"] or words in installs, line
    options = re.findall(r"`(--\w+)", README.split("## Use it on your own data")[1])
    assert set(options) <= set(cli._file_parser()._option_string_actions)


def test_the_table_of_files_names_every_module():
    part = README.split("## Files")[1].split("```")[0]
    named = re.findall(r"^\| `(\w+)\.py` \|", part, re.MULTILINE)
    modules = {path.stem for path in (ROOT / "src" / "unroll").glob("*.py")}
    assert sorted(named) == sorted(modules - {"__init__", "__main__"})


def linked_file(target):
    """What a link of the README leads to. The badge leads to a page on GitHub, made from a file."""
    name = target.removeprefix("../../actions/workflows/").removesuffix("/badge.svg")
    return ROOT / (target if name == target else f".github/workflows/{name}")


def test_links_and_images():
    links = re.findall(r"(!?)\[([^\]]*)\]\(([^)]*)\)", README)
    assert len(links) > 8
    for image, alt, target in links:
        if not target.startswith("https://"):
            assert linked_file(target).exists(), target
        assert alt.strip() or not image, target


def test_the_links_of_the_summary():
    text = source("results/summary.md")
    heads = {
        re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-")
        for h in re.findall(r"^#+ (.+)$", text, re.MULTILINE)
    }
    links = re.findall(r"\]\(([^)]+)\)", text)
    assert links
    for link in links:
        if link.startswith("#"):
            assert link[1:] in heads, link
        else:
            assert (ROOT / "results" / link).exists(), link


def test_the_page_loads_nothing_from_the_internet():
    for name in ("index.html", "page.js", "unroll.js", "style.css"):
        code = re.sub(r"<a\s[^>]*>", "", source(f"web/{name}"))
        code = code.replace('"http://www.w3.org/2000/svg"', "")  # a name, not an address to load
        assert not re.search(r"""https?:|["'(]//\w|@import|\bfetch\(|XMLHttpRequest""", code), name
