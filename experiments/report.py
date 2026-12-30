"""Tables from the CSV files: results/summary.md and the blocks in the README.

python experiments/report.py [--results results] [--readme README.md] [--check]

A block in the README is a pair of marks, <!-- results:NAME --> and <!-- /results -->, each on its
own line. Everything between them is written again. The project's README is only filled from the
project's own results: for another folder name a file with --readme, or only its summary is written.
--check writes nothing and ends with 1 when the README or the summary is not what the CSV files
give. A table whose file is missing is left out (in the README: left as it is), the rest is made,
and the command ends with 1.

Every number in a table is a count of rolls or a median over rolls.
"""

import argparse
import csv
import importlib
import json
import re
import sys
from pathlib import Path

import numpy as np

PROJECT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT / "src"))  # the experiment modules import the package

import repair  # noqa: E402
import simple  # noqa: E402
from common import NOTEBOOK_SEED, TUNING_SEEDS, N, best_of, decide  # noqa: E402
from limits import FITS_TRIED, THREADS_TRIED, choose_limits, is_right, runs_of, try_limits  # noqa: E402
from unroll.repair import FITS, KS, LIMITS, THREAD  # noqa: E402

MARK = re.compile(r"(<!-- results:(\S+?) -->\n)(.*?)(<!-- /results -->)", re.DOTALL)
GOOD = 0.1  # a map is good when its map error is at most this
SAME = 0.005  # errors closer than this count as equal
LITTLE_NOISE = 0.3  # up to here the text says "little noise"
NOTEBOOK_K = 8
ROLES = {
    "notebook": "My notebook's setting",
    "usual": f"Usual map, best of {len(simple.KS)} settings",
    "both": f"Both ends must choose, {NOTEBOOK_K} neighbours",
    "tool": "This tool",
    "hand": "Wrong edges removed by hand",
}
SHAPE_LABELS = {
    "roll": "Swiss roll",
    "s": "S-curve",
    "window": "Roll with a window",
    "bowl": "Half ball (bowl)",
    "tube": "Tube",
}
NO_SHEET = ("bowl", "tube")  # no flat map keeps their distances


class ReportError(Exception):
    """The message is meant for the user."""


# Reading.


def value(text):
    if text == "":
        return None
    for kind in (int, float):
        try:
            return kind(text)
        except ValueError:
            pass
    return text


def read(folder, file):
    """The rows of one CSV file, as dicts. The columns must be the ones the experiment writes."""
    experiment = file.removesuffix(".csv")
    command = f"python experiments/run.py --only {experiment}"
    path = folder / file
    if not path.exists():
        raise ReportError(f"{file} is missing in {folder.name}. Make it with: {command}")
    columns = importlib.import_module(experiment).FILES[file]
    with open(path, newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    if not rows or rows[0] != columns:
        expected = ",".join(columns)
        raise ReportError(f"{file}: the columns must be {expected}. Make it again with: {command}")
    if len(rows) == 1:
        raise ReportError(f"{file} has no rows. Make it again with: {command}")
    return [dict(zip(columns, map(value, row), strict=True)) for row in rows[1:]]


def test_rows(folder, file):
    """The rows of the test rolls: never a tuning seed, and not the notebook's own roll."""
    rows = read(folder, file)
    if any(row["seed"] in TUNING_SEEDS for row in rows):
        raise ReportError(f"{file} has tuning seeds; results are counted on test rolls only")
    return [row for row in rows if row["seed"] != NOTEBOOK_SEED]


def points_used(folder, experiment):
    """How many points a roll had: fewer in a quick trial run, as setup.json says."""
    path = folder / "setup.json"
    setup = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    quick = setup.get(experiment, {}).get("quick", False)
    return importlib.import_module(experiment).QUICK_N if quick else N


def grouped(rows, key):
    """{value of `key`: the rows that have it}, in the order of the values."""
    groups = {}
    for row in rows:
        groups.setdefault(row[key], []).append(row)
    return dict(sorted(groups.items()))


# Counting and writing.


def is_good(error):
    return error <= GOOD


def of(count, total):
    return f"{count} of {total}"


def good_maps(errors):
    errors = list(errors)
    return of(sum(map(is_good, errors)), len(errors))


def good_and_median(errors):
    """'84 (0.049)': how many maps are good, and the median error of all of them."""
    errors = list(errors)
    return f"{sum(map(is_good, errors))} ({middle(errors)})"


def same_number(groups):
    """How many rolls every group has. Counts in one table must be out of the same number."""
    sizes = sorted({len(group) for group in groups})
    if len(sizes) != 1:
        raise ReportError(f"not the same number of rolls everywhere: {sizes}")
    return sizes[0]


def short(count):
    """The median of some counts: 2.5 stays 2.5, 233.5 becomes 234."""
    return f"{count:g}" if count < 10 else f"{count:.0f}"


def middle(values, places=3, half=False):
    """The median; with half=True also the range that holds the middle half of the values."""
    values = list(values)
    if not values:
        return "-"
    text = f"{np.median(values):.{places}f}"
    if half:
        low, high = np.percentile(values, (25, 75))
        text += f" ({low:.{places}f} to {high:.{places}f})"
    return text


GOOD_RULE = f"A good map has a map error of at most {GOOD}."


def table(header, rows, words=1):
    """A Markdown table. The first `words` columns hold words, the others numbers."""
    align = ["---"] * words + ["--:"] * (len(header) - words)
    return "".join("| " + " | ".join(map(str, line)) + " |\n" for line in [header, align, *rows])


def under(*sentences):
    """The short text below a table."""
    return "\n" + " ".join(s for s in sentences if s) + "\n"


# One wrong edge, and the notebook's luck.


def one_edge_block(folder):
    groups = grouped(test_rows(folder, "one_edge.csv"), "added")
    rows = []
    for added, here in groups.items():
        found = [r["map_error"] for r in here]
        share = 100 * np.median([r["share_of_pairs"] for r in here])
        misfits = middle((r["misfit"] for r in here), places=4)
        rows.append([added, good_maps(found), middle(found), f"{share:.0f}%", misfits])
    header = [
        "Wrong edges added",
        "Good maps",
        "Map error",
        "Pairs of points whose way uses one",
        "Misfit",
    ]
    rolls = max(len(here) for here in groups.values())
    noise = importlib.import_module("one_edge").NOISE
    return table(header, rows, words=0) + under(
        f"Counted on {rolls} test rolls ({N} points, noise {noise:g}).",
        "First all wrong edges were removed from the usual graph with "
        f"{importlib.import_module('one_edge').K} neighbours, with the truth at hand. Then some "
        "were put back.",
        "A roll with too few wrong edges to put back is left out of that row."
        if any(len(here) < rolls for here in groups.values())
        else "",
        "Map error, pairs and misfit: medians over the rolls.",
        GOOD_RULE,
    )


def chosen_k(rolls, field):
    """{seed: the row of the k with the smallest `field`} from {seed: rows}."""
    return {seed: min(rows, key=lambda r: r[field]) for seed, rows in rolls.items()}


def luck_rows(folder):
    """At the notebook's noise: (test rolls as {seed: rows}, rows of the notebook's roll)."""
    noise = importlib.import_module("luck").NOTEBOOK_NOISE
    rolls = grouped([r for r in test_rows(folder, "luck.csv") if r["noise"] == noise], "seed")
    own = [r for r in read(folder, "luck.csv") if r["seed"] == NOTEBOOK_SEED]
    if not own or not rolls:
        raise ReportError(
            f"luck.csv needs the notebook's roll (seed {NOTEBOOK_SEED}) and test rolls at noise "
            f"{noise:g}"
        )
    return rolls, own


def luck_line(label, picked, own):
    """One row of the table: `picked` has one row for each test roll."""
    word = "good" if is_good(own["map_error"]) else "not good"
    found = [r["map_error"] for r in picked]
    return [
        label,
        short(np.median([r["wrong"] for r in picked])),
        good_maps(found),
        middle(found),
        f"{word} ({own['map_error']:.3f})",
    ]


def luck_block(folder):
    rolls, own = luck_rows(folder)
    every = [r for rows in rolls.values() for r in rows]
    rows = []
    for k, picked in grouped(every, "k").items():
        rows.append(luck_line(k, picked, next(r for r in own if r["k"] == k)))
    for label, field in (
        ("The best for each roll, chosen with the truth", "map_error"),
        ("The best for each roll, chosen by the misfit", "misfit"),
    ):
        mine = min(own, key=lambda r: r[field])
        rows.append(luck_line(label, list(chosen_k(rolls, field).values()), mine))
    header = ["Neighbours", "Wrong edges", "Good maps", "Map error", "My notebook's roll"]
    noise = importlib.import_module("luck").NOTEBOOK_NOISE
    return table(header, rows) + under(
        f"The usual graph on {len(rolls)} test rolls ({points_used(folder, 'luck')} points, noise "
        f"{noise:g}). Wrong edges and map error: medians over the rolls.",
        f"My notebook used {NOTEBOOK_K} neighbours and one roll, seed {NOTEBOOK_SEED}, which is "
        "not among the test rolls.",
        GOOD_RULE,
    )


# The repair.


def is_candidate(row):
    """One of the graphs that unroll itself chooses from."""
    return row["repair"] in ("plain", "mutual") or row["repair"].startswith("plane")


def roles(run):
    """The graphs of one run that the tables compare."""
    with_8 = {r["repair"]: r for r in run if r.get("k") == NOTEBOOK_K}
    return {
        "notebook": with_8["plain"],
        "usual": next(r for r in run if r["repair"] == "usual"),
        "both": with_8["mutual"],
        "tool": next(r for r in run if r["chosen"] == 1),
        # As the tool would: of the graphs cleaned with the truth, the smallest misfit.
        "hand": min((r for r in run if r["repair"] == "truth"), key=lambda r: r["misfit"]),
    }


def simple_rows(folder, way, flag):
    """{(shape, n, noise, seed): the graph of one simple way}, "smallest" misfit or "chosen"."""
    rows = [r for r in test_rows(folder, "simple.csv") if r["way"] == way and r[flag] == 1]
    return {(r["shape"], r["n"], r["noise"], r["seed"]): r for r in rows}


def repair_runs(folder):
    """{noise: {seed: all rows of that run}}. The usual map of each roll comes from simple.csv.

    The tool itself only tries three usual graphs. To compare with these would be unfair: the usual
    map gets many settings, and for each roll the one with the smallest misfit.
    """
    usual, n = simple_rows(folder, "usual", "smallest"), points_used(folder, "repair")
    found = {}
    for noise, rows in grouped(test_rows(folder, "repair.csv"), "noise").items():
        found[noise] = grouped(rows, "seed")
        for seed, run in found[noise].items():
            if ("roll", n, noise, seed) not in usual:
                raise ReportError(
                    f"simple.csv lacks seed {seed} at noise {noise:g}, which repair.csv has. "
                    "Make both again with: python experiments/run.py --only repair,simple"
                )
            run.append(usual["roll", n, noise, seed] | {"repair": "usual", "chosen": 0})
    return found


def errors(runs, role):
    """{seed: map error of one role}."""
    return {seed: roles(run)[role]["map_error"] for seed, run in runs.items()}


def hand_note(runs):
    """A graph cleaned by hand can show wrong edges again; say where."""
    places = []
    for noise, here in runs.items():
        left = [roles(run)["hand"]["wrong_left"] for run in here.values()]
        again = [count for count in left if count > 0]
        if again:
            places.append(
                f"noise {noise:g}: {of(len(again), len(left))} rolls, median "
                f"{np.median(again):g} in each of these"
            )
    if not places:
        return ""
    return (
        f"Some graphs cleaned by hand show wrong edges again ({'; '.join(places)}): "
        "removing edges changes the median edge length, which the definition uses."
    )


def trusted_and_wrong(rows):
    """'81, 0 wrong': how many maps the tool trusts, and how many of these are not good."""
    trusted = [r for r in rows if r["answer"] != "no map"]
    return f"{len(trusted)}, {sum(not is_good(r['map_error']) for r in trusted)} wrong"


def repair_block(folder):
    runs = repair_runs(folder)
    rows = []
    for noise, here in runs.items():
        cells = {role: good_and_median(errors(here, role).values()) for role in ROLES}
        tool = [roles(run)["tool"] for run in here.values()]
        rows.append(
            [
                f"{noise:g}",
                cells["notebook"],
                cells["usual"],
                cells["both"],
                cells["tool"],
                trusted_and_wrong(tool),
                cells["hand"],
            ]
        )
    header = [
        "Noise",
        ROLES["notebook"],
        ROLES["usual"],
        ROLES["both"],
        ROLES["tool"],
        "Trusted by this tool",
        ROLES["hand"],
    ]
    return table(header, rows) + under(
        f"Good maps of {same_number(runs.values())} test rolls with "
        f"{points_used(folder, 'repair')} points, and in brackets the median map error of all of "
        f"them. {GOOD_RULE}",
        f"My notebook's setting: {NOTEBOOK_K} neighbours. Usual map: {simple.KS[0]} to "
        f"{simple.KS[-1]} neighbours, for each roll the number with the smallest misfit. By hand: "
        f"with the truth, from graphs with {', '.join(map(str, KS[:-1]))} and {KS[-1]} "
        "neighbours; the smallest misfit counts.",
    )


# Is there something simpler, and which part does the work?

_SETTINGS = f"{simple.KS[0]} to {simple.KS[-1]} neighbours"
_OWN = f"{', '.join(map(str, KS[:-1]))} or {KS[-1]} neighbours"
WAYS = {  # name: (label, number of graphs)
    "usual": (f"Usual graph, {_SETTINGS}", len(simple.KS)),
    "radius": (f"All points within a radius, {len(simple.RADII)} radii", len(simple.RADII)),
    "both": (f"Both ends must choose, {_SETTINGS}", len(simple.KS)),
    "mutual": (f"Both ends must choose, {_OWN}", len(KS)),
    "plane": (f"Plane check, {_OWN}", len(KS) * len(LIMITS)),
    "tool": ("This tool", len(KS) * (2 + len(LIMITS))),
    # Each start and the graph after each cut.
    "cut": ("Cut the busiest edge", f"up to {len(repair.CUT_KS) * (repair.MOST_CUTS + 1)}"),
}


def choice(run, way):
    """(row, trusted): what the rule takes when it has the graphs of one way only.

    None: the run has no graph of this way.
    """
    if way == "tool":
        row, answer = decide([r for r in run if is_candidate(r)])
        return row, answer != "no map"
    own = [r for r in run if r["repair"].startswith(way)]
    return best_of(own) if own else None


def way_on_rolls(folder, way):
    """{noise: [(row, trusted)]} on the rolls of repair.csv."""
    runs, n = repair_runs(folder), points_used(folder, "repair")
    if way in ("usual", "radius", "both"):
        rows = simple_rows(folder, way, "chosen")
        found = {x: [rows["roll", n, x, seed] for seed in here] for x, here in runs.items()}
        return {x: [(row, row["trusted"] == 1) for row in here] for x, here in found.items()}
    found = {x: [choice(run, way) for run in here.values()] for x, here in runs.items()}
    return {x: [pair for pair in here if pair is not None] for x, here in found.items()}


def way_on_new_data(folder, way):
    """[(row, trusted)] on the runs of trust.csv; empty when the way was not tried there."""
    runs = runs_of(test_rows(folder, "trust.csv"))
    if way in ("usual", "radius", "both"):
        rows = simple_rows(folder, way, "chosen")
        found = [rows[r["shape"], r["n"], r["noise"], r["seed"]] for r, *_ in runs]
        return [(row, row["trusted"] == 1) for row in found]
    # The file has every graph that could be trusted. A run without one of this way has no map.
    return [pair for pair in (choice(run, way) for run in runs) if pair is not None]


def right_and_wrong(pairs):
    """Of the maps that are trusted."""
    right = [is_right(row) for row, trusted in pairs if trusted]
    return sum(right), len(right) - sum(right)


def ways_block(folder):
    rows, wrong = [], []
    for way, (label, graphs) in WAYS.items():
        rolls = way_on_rolls(folder, way)
        most = max(map(len, way_on_rolls(folder, "tool").values()))
        counts = {noise: right_and_wrong(pairs) for noise, pairs in rolls.items()}
        cells = [
            right if len(rolls[noise]) == most else of(right, len(rolls[noise]))
            for noise, (right, _) in counts.items()
        ]
        little = [
            row["map_error"] for x, pairs in rolls.items() if x <= LITTLE_NOISE for row, _ in pairs
        ]
        new = ("-", "-") if way == "cut" else right_and_wrong(way_on_new_data(folder, way))
        rows.append([label, graphs, *cells, middle(little), *new])
        bad = sum(wrong_ for _, wrong_ in counts.values())
        if bad:
            wrong.append(
                f"{label[0].lower()}{label[1:]}: {of(bad, sum(map(sum, counts.values())))}"
            )
    header = [
        "Way to make the graph",
        "Graphs",
        *(f"Noise {noise:g}" for noise in rolls),
        "Map error",
        "New data: right",
        "New data: wrong",
    ]
    runs = len(runs_of(test_rows(folder, "trust.csv")))
    cut = max(map(len, way_on_rolls(folder, "cut").values()))
    return table(header, rows) + under(
        f"Noise: how many maps of the {most} test rolls are good and trusted; cutting was tried "
        f"on {cut} of them. Map error: median over the rolls with noise up to {LITTLE_NOISE}. New "
        f'data: the {runs:,} data sets of "When can a map be trusted?", how many trusted maps are '
        "right and how many are wrong.",
        "Each way chooses among its own graphs only, with the misfit and the limits of this tool.",
        "Trusted but wrong on the rolls: " + ("; ".join(wrong) if wrong else "no map") + ".",
    )


# Other shapes.


def shape_runs(folder):
    """{(shape, noise): {seed: rows}} in the order of the experiment."""
    rows = test_rows(folder, "shapes.csv")
    found = {}
    for row in rows:
        found.setdefault((row["shape"], row["noise"]), {}).setdefault(row["seed"], []).append(row)
    order = [kind for kind in importlib.import_module("shapes").KINDS if kind in found]
    return {kind: found[kind] for kind in order + [k for k in found if k not in order]}


def shape_label(name, noise):
    if name != "pictures":
        return SHAPE_LABELS[name]
    return "Pictures of a house" if noise == 0 else "The same with noise"


def usual_and_chosen(runs):
    return [
        (next(r for r in run if r["usual"] == 1), next(r for r in run if r["chosen"] == 1))
        for run in runs.values()
    ]


def is_wrong_map(name, row):
    """A bowl or a tube has no flat map, so no map of one is right."""
    return name in NO_SHEET or not is_good(row["map_error"])


def shape_line(name, noise, runs):
    pairs = usual_and_chosen(runs)
    chosen = [tool for _, tool in pairs]
    said = [row["answer"] for row in chosen]
    start = [shape_label(name, noise), *(said.count(answer) for answer in ANSWER_WORDS)]
    if name == "pictures":  # no truth about ways or about a sheet
        return [*start, "-", "-", "-", "-"]
    trusted = [row for row in chosen if row["answer"] != "no map"]
    return [
        *start,
        sum(is_wrong_map(name, row) for row in trusted),
        middle(usual["way_error"] for usual, _ in pairs),
        middle(tool["way_error"] for tool in chosen),
        sum(tool["way_error"] - usual["way_error"] > SAME for usual, tool in pairs),
    ]


def refused_good(found):
    """Good maps that the tool did not trust, for the shapes that have a flat truth."""
    parts = []
    for (name, noise), runs in found.items():
        if name == "pictures" or name in NO_SHEET:
            continue
        chosen = [tool for _, tool in usual_and_chosen(runs)]
        good = [r for r in chosen if is_good(r["map_error"])]
        refused = sum(r["answer"] == "no map" for r in good)
        parts.append(f"{shape_label(name, noise)} {of(refused, len(good))}")
    return f"Good maps that were shown but not trusted: {'; '.join(parts)}." if parts else ""


def pictures_note(found):
    """How well can the two angles be read from the tool's map?"""
    parts = []
    for (name, noise), runs in found.items():
        if name == "pictures":
            chosen = [tool for _, tool in usual_and_chosen(runs)]
            turn, tilt = (
                middle((r[f"r2_{angle}"] for r in chosen), places=2) for angle in ("turn", "tilt")
            )
            parts.append(f"{shape_label(name, noise).lower()}: turn {turn}, tilt {tilt}")
    if not parts:
        return ""
    return (
        "How well the two angles can be read from the map (median R2 of a straight-line fit, 1 is "
        f"exact): {'; '.join(parts)}."
    )


def shapes_block(folder):
    found = shape_runs(folder)
    rows = [shape_line(name, noise, runs) for (name, noise), runs in found.items()]
    header = [
        "Shape",
        "Nothing to repair",
        "Repaired",
        "No map to trust",
        "Trusted but wrong",
        "Way error before",
        "Way error after",
        "Made worse",
    ]
    noises = sorted({noise for name, noise in found if name != "pictures"})
    level = f"noise {', '.join(f'{x:g}' for x in noises)} for the surfaces"
    for noise in sorted({noise for name, noise in found if name == "pictures" and noise > 0}):
        level += f", {noise:g} for the noisy pictures"
    return table(header, rows) + under(
        f"Each shape {same_number(found.values())} times, {points_used(folder, 'shapes')} points, "
        f"{level}.",
        "Way error: like the map error, but for the ways in the graph and without a change of "
        "scale; median, for the best usual graph that this tool tries (before) and for the graph "
        f"it takes (after). Made worse: way error higher by more than {SAME}.",
        "A bowl or a tube has no flat map, so every trusted map of one is wrong. For pictures the "
        "true ways are not known.",
        refused_good(found),
        pictures_note(found),
    )


# When can a map be trusted?


def judged(run):
    """One run of limits.py or trust.py: what the rule does, and what the misfit alone would."""
    chosen, answer = decide(run)
    # "Misfit alone": no limit on the busiest edge, and links are allowed.
    other, other_answer = decide([row | {"links": 0} for row in run], FITS, 1.0)
    return {
        "right": int(run[0]["right_maps"]) > 0,
        "trusted": answer != "no map",
        "wrong": answer != "no map" and not is_right(chosen),
        "alone": other_answer != "no map",
        "alone_wrong": other_answer != "no map" and not is_right(other),
    }


TRUST_HEADER = [
    "Runs",
    "A right map among the 15",
    "Trusted",
    "Of these wrong",
    "Misfit alone: trusted",
    "Misfit alone: of these wrong",
]
TRUST_NOTE = (
    f"A map is right when its map error is at most {GOOD}; no map of a bowl or a tube is right.",
    f"Trusted: misfit at most {FITS}, no edge on more than {THREAD:.0%} of all ways, and no extra "
    "edges to hold the graph together. Misfit alone: trusted by the misfit only.",
)


def trust_line(labels, runs):
    found = [judged(run) for run in runs]
    total = {key: sum(f[key] for f in found) for key in found[0]}
    return [
        *labels,
        len(runs),
        total["right"],
        total["trusted"],
        of(total["wrong"], total["trusted"]),
        total["alone"],
        of(total["alone_wrong"], total["alone"]),
    ]


def trust_block(folder):
    rows = test_rows(folder, "trust.csv")
    body = [trust_line([n], runs_of(here)) for n, here in grouped(rows, "n").items()]
    body.append(trust_line(["All"], runs_of(rows)))
    return table(["Points", *TRUST_HEADER], body) + under(
        "Runs on test seeds, all shapes and noise levels together.", *TRUST_NOTE
    )


# Size, other methods, digits.


def size_block(folder):
    body = []
    for n, of_size in grouped(test_rows(folder, "size.csv"), "n").items():
        for noise, here in grouped(of_size, "noise").items():
            tool = [r for r in here if r["graph"] == "chosen"]
            usual = [r["map_error"] for r in here if r["graph"] == "plain"]
            truth = grouped([r for r in here if r["graph"] == "truth"], "seed").values()
            hand = [min(rows, key=lambda r: r["misfit"]) for rows in truth]
            found = [r["map_error"] for r in tool]
            body.append(
                [
                    n,
                    f"{noise:g}",
                    good_maps(usual),
                    good_maps(found),
                    trusted_and_wrong(tool),
                    middle(found),
                    middle(r["map_error"] for r in hand),
                    middle((r["seconds"] for r in tool), places=1),
                ]
            )
    header = [
        "Points",
        "Noise",
        "Usual map: good",
        "This tool: good",
        "Trusted",
        "Map error",
        "Map error, wrong edges removed by hand",
        "Seconds",
    ]
    return table(header, body, words=0) + under(
        f"Usual map: the best of {_OWN}, by the misfit. All other columns: this tool. {GOOD_RULE} "
        "Map errors and seconds: medians over the test rolls. Seconds: one call, one process.",
    )


def methods_by_noise(folder):
    """{noise: {method: rows}}."""
    found = {}
    for noise, rows in grouped(test_rows(folder, "methods.csv"), "noise").items():
        for row in rows:
            found.setdefault(noise, {}).setdefault(row["method"], []).append(row)
    return found


def best_rows(rows):
    """{seed: the row with the smallest map error}: the setting chosen with the truth."""
    return chosen_k(grouped(rows, "seed"), "map_error")


def one_setting(rows):
    """The setting with the most good maps over all rolls, then the smallest median error."""
    settings = {}
    for row in rows:
        settings.setdefault(row["setting"], []).append(row)

    def score(here):
        found = [r["map_error"] for r in here]
        return sum(map(is_good, found)), -np.median(found)

    return max(settings.values(), key=score)


def method_line(method, rows):
    name = "This tool (without the truth)" if method == "unroll" else method
    if rows[0]["status"] != "ok":
        return [name, rows[0]["status"], "-", "-", "-"]
    best, same = best_rows(rows).values(), one_setting(rows)
    setting = same[0]["setting"]
    return [
        name,
        good_and_median(r["map_error"] for r in best),
        good_and_median(r["map_error"] for r in same),
        "-" if setting is None else setting,
        middle(r["trust"] for r in best),
    ]


def methods_table(methods):
    header = [
        "Method",
        "Best setting for each roll, chosen with the truth",
        "One setting for all rolls",
        "That setting",
        "Neighbours kept",
    ]
    return table(header, [method_line(name, rows) for name, rows in methods.items()])


def tool_answers(rows):
    refused = sum(r["answer"] == "no map" for r in rows)
    wrong = sum(r["answer"] != "no map" and not is_good(r["map_error"]) for r in rows)
    return (
        f"This tool said that no map can be trusted on {of(refused, len(rows))} rolls, and "
        f"trusted a wrong map on {of(wrong, len(rows))}."
    )


IN_SUMMARY = "[results/summary.md](results/summary.md)"
METHODS_NOTE = (
    f"{GOOD_RULE} Both kinds of setting are chosen with the truth, except for this tool, which "
    "never sees it.",
    "A setting is a number of neighbours, or the perplexity for t-SNE.",
    "Neighbours kept: trustworthiness (1 is all), median, at the best setting for each roll.",
)


def methods_block(folder):
    """The smallest noise level, the notebook's; the others are in the summary."""
    found = methods_by_noise(folder)
    noise, methods = next(iter(found.items()))
    rolls = len(grouped(methods["unroll"], "seed"))
    return methods_table(methods) + under(
        f"Good maps of {rolls} test rolls with {points_used(folder, 'methods')} points and noise "
        f"{noise:g}, and in brackets the median map error.",
        *METHODS_NOTE,
        tool_answers(methods["unroll"]),
        f"Other noise levels: {IN_SUMMARY}." if len(found) > 1 else "",
    )


ANSWER_WORDS = {
    "fits": "nothing to repair",
    "repaired": "repaired",
    "no map": "no map can be trusted",
}


def digits_rows(folder, method="unroll"):
    """(rows of the other samples, rows of the notebook's sample)."""
    every = read(folder, "digits.csv")
    others = [r for r in test_rows(folder, "digits.csv") if r["method"] == method]
    own = [r for r in every if r["method"] == method and r["seed"] == NOTEBOOK_SEED]
    if not others or not own:
        raise ReportError(f"digits.csv needs rows of {method} for seed {NOTEBOOK_SEED} and others")
    return others, own


def digits_block(folder):
    others, own = digits_rows(folder)
    mine = grouped(own, "dims")
    rows = []
    for dims, here in grouped(others, "dims").items():
        misfits = [r["misfit"] for r in here]
        rows.append([dims, middle(misfits, places=4), f"{mine[dims][0]['misfit']:.4f}"])
    answers = [here[0]["answer"] for here in grouped(others, "seed").values()]
    counts = ", ".join(
        f"{words}: {of(answers.count(answer), len(answers))}"
        for answer, words in ANSWER_WORDS.items()
    )
    header = ["Dimensions", "Misfit, other samples (median)", "Misfit, my notebook's sample"]
    return table(header, rows, words=0) + under(
        f"Handwritten digits, {len(answers)} samples beside the notebook's own (not counted in "
        "the median), this tool's graph.",
        f"The tool's answer with two dimensions on those samples: {counts}.",
        f"On the notebook's sample: {ANSWER_WORDS[own[0]['answer']]}.",
        f"A map is trusted only with a misfit of at most {FITS}.",
    )


BLOCKS = {
    "one_edge": ("One wrong edge", one_edge_block),
    "luck": ("Was the notebook's roll lucky?", luck_block),
    "repair": ("The repair, by noise", repair_block),
    "ways": ("Which repair does the work?", ways_block),
    "shapes": ("Other shapes", shapes_block),
    "trust": ("When can a map be trusted?", trust_block),
    "size": ("Size", size_block),
    "methods": ("Other methods", methods_block),
    "digits": ("Handwritten digits", digits_block),
}


# What the summary has on top of the blocks.


def middle_half(folder):
    runs = repair_runs(folder)
    rows = [
        [f"{noise:g}", *(middle(errors(here, role).values(), half=True) for role in ROLES)]
        for noise, here in runs.items()
    ]
    return table(["Noise", *ROLES.values()], rows) + under(
        "Map error: median over the test rolls, and in brackets the middle half.", hand_note(runs)
    )


def alarm_table(folder):
    rows = []
    for noise, here in repair_runs(folder).items():
        maps = [r for run in here.values() for r in run if is_candidate(r)]
        good = [r for r in maps if is_good(r["map_error"])]
        bad = [r for r in maps if not is_good(r["map_error"])]
        rows.append(
            [
                f"{noise:g}",
                of(sum(r["misfit"] <= FITS for r in good), len(good)),
                of(sum(r["misfit"] > FITS for r in bad), len(bad)),
            ]
        )
    header = ["Noise", f"Good maps with misfit up to {FITS}", f"Bad maps with misfit above {FITS}"]
    return table(header, rows) + under(
        f"All maps of the 15 graphs on every test roll. Bad: map error above {GOOD}.",
        "This is the misfit alone, without the other two conditions of trust.",
    )


def limits_table(folder):
    rows = read(folder, "limits.csv")
    try:
        tried = {(fits, thread): (r, w) for fits, thread, r, w in try_limits(rows)}
        fits, thread = choose_limits(rows)
    except ValueError as error:
        raise ReportError(f"limits.csv: {error}") from None
    body = [
        [f"{f:g}", *("{} / {}".format(*tried[f, t]) for t in THREADS_TRIED)] for f in FITS_TRIED
    ]
    header = ["Misfit up to", *(f"busiest edge up to {t:.3g}" for t in THREADS_TRIED)]
    same = "the same as" if (fits, thread) == (FITS, THREAD) else "NOT the same as"
    return table(header, body) + under(
        f"Right maps trusted / wrong maps trusted, on {len(runs_of(rows))} runs of the tuning "
        "data. These are not results.",
        f"The rule (most right maps, at most 1 wrong in 200 trusted) takes misfit {fits:g} and "
        f"busiest edge {thread:.3g}: {same} the pair in the package ({FITS:g} and {THREAD:.3g}).",
    )


def trust_by_shape(folder):
    groups = {}
    for row in test_rows(folder, "trust.csv"):
        groups.setdefault((row["shape"], row["noise"]), []).append(row)
    rows = [
        trust_line([SHAPE_LABELS[shape], f"{noise:g}"], runs_of(here))
        for (shape, noise), here in groups.items()
    ]
    return table(["Shape", "Noise", *TRUST_HEADER], rows, words=2) + under(
        "Runs on test seeds, all numbers of points together.", *TRUST_NOTE
    )


def smallest_misfit(run):
    return min((r for r in run if is_candidate(r)), key=lambda r: r["misfit"])


def rule_table(folder):
    """What the rule does, and the good maps that its caution costs."""
    rows = []
    for noise, here in repair_runs(folder).items():
        tool = [roles(run)["tool"] for run in here.values()]
        said = [row["answer"] for row in tool]
        refused = [run for run, answer in zip(here.values(), said) if answer == "no map"]
        had = sum(any(is_candidate(r) and is_good(r["map_error"]) for r in run) for run in refused)
        rows.append(
            [
                f"{noise:g}",
                *(said.count(answer) for answer in ANSWER_WORDS),
                of(had, len(refused)),
                good_maps(r["map_error"] for r in tool),
                good_maps(smallest_misfit(run)["map_error"] for run in here.values()),
            ]
        )
    header = [
        "Noise",
        "A usual graph stayed",
        "A repair was taken",
        "No map trusted",
        "although a good one was among the 15",
        "Good maps",
        "Good maps if the smallest misfit always won",
    ]
    return table(header, rows) + under(
        "This tool on the test rolls.",
        "If the smallest misfit always won, no map would ever be refused, and nobody would know "
        "which maps to trust.",
    )


def edges_table(folder):
    rows = []
    for noise, here in repair_runs(folder).items():
        removed, share, left = [], [], []
        for run in here.values():
            tool = roles(run)["tool"]
            if tool["answer"] != "repaired":
                continue
            usual = next(r for r in run if r["repair"] == "plain" and r["k"] == tool["k"])
            removed.append(tool["right_removed"])
            share.append(100 * tool["right_removed"] / usual["edges"])
            left.append(tool["wrong_left"])
        rows.append(
            [
                f"{noise:g}",
                len(removed),
                middle(removed, places=0),
                middle(share, places=1) + ("%" if share else ""),
                of(sum(x > 0 for x in left), len(left)),
                middle(left, places=0),
            ]
        )
    header = [
        "Noise",
        "Repaired rolls",
        "Right edges removed",
        "as share of all edges",
        "Rolls with wrong edges left",
        "Wrong edges left",
    ]
    return table(header, rows) + under(
        "The rolls that this tool repaired. Edge numbers: medians over these rolls.",
        "Share: of the edges of the plain graph with the same number of neighbours.",
    )


def methods_all_noise(folder):
    text = []
    for noise, methods in methods_by_noise(folder).items():
        answers = under(tool_answers(methods["unroll"]))
        text.append(f"Noise {noise:g}:\n\n{methods_table(methods)}{answers}")
    return "\n".join(text) + under(
        "Good maps, and in brackets the median map error.", *METHODS_NOTE
    )


EXTRA = {
    "The repair, with the middle half": middle_half,
    "The misfit as an alarm": alarm_table,
    "How the two limits were chosen": limits_table,
    "Trust, for each shape and noise level": trust_by_shape,
    "What the rule does, and what it costs": rule_table,
    "Edges removed and edges left": edges_table,
    "Other methods, all noise levels": methods_all_noise,
}


# The summary, the README and the command.


def made(make, folder, missing):
    """The table, or None with the reason added to `missing`."""
    try:
        return make(folder)
    except ReportError as error:
        missing.append(str(error))
        return None


def summary_text(folder, missing):
    parts = [
        "# Results\n\nWritten by `python experiments/report.py` from the CSV files in this "
        "folder. Map errors are medians over rolls.\n"
    ]
    sections = [*BLOCKS.values(), *EXTRA.items()]
    for title, make in sections:
        body = made(make, folder, missing) or "Not made: a file is missing or not right.\n"
        # In the README this link leads here; from here it leads to the longer table.
        body = body.replace(IN_SUMMARY, "[further down](#other-methods-all-noise-levels)")
        parts.append(f"## {title}\n\n{body}")
    return "\n".join(parts)


def fill(text, folder, missing):
    """The README with every block written again, and the names of the blocks that changed."""
    changed = []

    def block(match):
        name = match[2]
        if name not in BLOCKS:
            raise ReportError(f"unknown block in the README: {name}")
        if "<!-- results:" in match[3]:
            raise ReportError(f"the block {name} in the README has no end mark")
        body = made(BLOCKS[name][1], folder, missing)
        if body is None:
            return match[0]
        if body != match[3]:
            changed.append(name)
        return match[1] + body + match[4]

    filled, count = MARK.subn(block, text)
    if count != text.count("<!-- results:"):
        raise ReportError("a results block in the README is not closed, or not on its own line")
    return filled, changed


def parse(argv):
    parser = argparse.ArgumentParser(description="Tables from the CSV files of the experiments.")
    parser.add_argument("--results", type=Path, default=PROJECT / "results")
    parser.add_argument("--readme", type=Path, help="README.md for the project's own results")
    parser.add_argument("--check", action="store_true", help="write nothing; 1 if out of date")
    args = parser.parse_args(argv)
    if args.readme is None and args.results.resolve() == PROJECT / "results":
        args.readme = PROJECT / "README.md"
    return args


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")


def stale_files(args, summary, changed):
    path = args.results / "summary.md"
    old = path.read_text(encoding="utf-8") if path.exists() else None
    stale = [f"the README block {name}" for name in changed]
    return stale + (["summary.md"] if old != summary else [])


def main(argv=None):
    """Exit code 0; 1 if something is missing, wrong or (with --check) out of date."""
    args = parse(argv)
    missing = []
    try:
        if not args.results.is_dir():
            raise ReportError(f"there is no folder {args.results.name}")
        readme, changed = None, []
        if args.readme is not None and args.readme.exists():
            readme, changed = fill(args.readme.read_text(encoding="utf-8"), args.results, missing)
    except ReportError as error:
        print(error, file=sys.stderr)
        return 1
    summary = summary_text(args.results, missing)
    for message in dict.fromkeys(missing):
        print(message, file=sys.stderr)
    if args.check:
        stale = stale_files(args, summary, changed)
        if stale:
            print(f"Not what the CSV files give: {', '.join(stale)}.", file=sys.stderr)
        return 1 if stale or missing else 0
    write(args.results / "summary.md", summary)
    if changed:
        write(args.readme, readme)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
