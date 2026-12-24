"""When can a map be trusted? The runs on the tuning seeds, and the choice of the two limits.

One job is one shape, size and noise level with one seed: the 15 candidates of unroll. Saved are
those whose misfit is small enough to be trusted under any limit that is tried, and in any case
the plain graph with the smallest misfit. trust.py makes the same runs with the test seeds.
"""

from common import (
    NOTEBOOK_SEED,
    QUICK_SEEDS,
    TEST_SEEDS,
    TUNING_SEEDS,
    decide,
    each_candidate,
    line,
    make,
    table,
)
from unroll.graph import distances

NAME = "limits"
COLUMNS = (
    "shape n noise seed k repair misfit links busiest map_error way_error best_plain "
    "right_maps".split()
)
FILES = {"limits.csv": COLUMNS}
SHAPE_NAMES, QUICK_SHAPES = ("roll", "s", "window", "bowl", "tube"), ("roll", "bowl")
SIZES, QUICK_SIZES = (100, 200, 300, 500), (100, 200)
NOISES, QUICK_NOISES = (0.1, 0.5, 1.0), (0.1, 1.0)
SEEDS_AT_500 = 25  # half as many: these runs take the longest

FITS_TRIED = tuple(thousandths / 1000 for thousandths in range(2, 13))
THREADS_TRIED = (0.2, 0.25, 0.3, 1 / 3, 0.4, 0.5, 1.0)
RIGHT = 0.1  # a map is right when its map error is at most this


def jobs_for(seeds, quick_seeds, quick):
    shapes = QUICK_SHAPES if quick else SHAPE_NAMES
    sizes = QUICK_SIZES if quick else SIZES
    noises = QUICK_NOISES if quick else NOISES
    return [
        ((shape, n, noise), seed)
        for shape in shapes
        for n in sizes
        for noise in noises
        for seed in (quick_seeds if quick else seeds[: SEEDS_AT_500 if n == 500 else None])
    ]


def jobs(quick):
    return jobs_for(TUNING_SEEDS, QUICK_SEEDS, quick)


def is_right(row):
    """A bowl or a tube has no flat map: its map error is empty, and no map of it is right."""
    return row["map_error"] not in (None, "") and float(row["map_error"]) <= RIGHT


def lines_of_run(data, seed):
    """The lines that are saved for one run."""
    name, n, noise = data
    shape = make(name, n, noise, seed)
    D = distances(shape.points)
    rows = [line(candidate, shape) for candidate in each_candidate(shape.points, D)]
    best_plain = min((r for r in rows if r["repair"] == "plain"), key=lambda r: r["misfit"])
    right_maps = sum(is_right(row) for row in rows)  # counted over all 15
    for row in rows:
        row.update(shape=name, n=n, noise=noise, seed=seed, right_maps=right_maps)
        row["best_plain"] = int(row is best_plain)
    return [row for row in rows if row["misfit"] <= max(FITS_TRIED) or row is best_plain]


def run(data, seed, quick):
    return {"limits.csv": table(COLUMNS, lines_of_run(data, seed))}


def runs_of(rows):
    """The lines of each run together."""
    runs = {}
    for row in rows:
        key = row["shape"], row["n"], row["noise"], row["seed"]
        runs.setdefault(key, []).append(row)
    return list(runs.values())


def try_limits(rows):
    """For every pair of limits: how many right and how many wrong maps would be trusted."""
    runs = runs_of(rows)
    for fits in FITS_TRIED:
        for thread in THREADS_TRIED:
            chosen = [decide(run, fits, thread) for run in runs]
            trusted = [row for row, answer in chosen if answer != "no map"]
            right = sum(is_right(row) for row in trusted)
            yield fits, thread, right, len(trusted) - right


def choose_limits(rows):
    """The pair (FITS, THREAD) that trusts the most right maps, at most 1 in 200 of them wrong.

    Of equal pairs the smaller FITS wins, then the smaller THREAD: max keeps the first one.
    """
    if any(int(row["seed"]) in (*TEST_SEEDS, NOTEBOOK_SEED) for row in rows):
        raise ValueError("the limits are chosen on the tuning seeds, never on the test seeds")
    allowed = [
        (right, fits, thread)
        for fits, thread, right, wrong in try_limits(rows)
        if wrong * 200 <= right + wrong
    ]
    if not allowed:
        raise ValueError("with every pair more than 1 in 200 trusted maps is wrong")
    _, fits, thread = max(allowed, key=lambda pair: pair[0])
    return fits, thread
