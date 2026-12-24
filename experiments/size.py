"""From 250 to 2,000 points: does more data help, and how long does unroll take?

One job is one test roll with one size and noise level. Saved: the usual map, the map of unroll,
and the graphs with the true wrong edges removed. run.py runs these jobs one at a time, so that
the seconds are honest.
"""

import time

from common import line, make, measure, table, test_seeds, without_wrong
from unroll.graph import distances
from unroll.repair import KS, unroll

NAME = "size"
FILES = {
    "size.csv": (
        "n noise seed graph k repair links misfit busiest trusted map_error way_error answer "
        "seconds".split()
    )
}
SIZES, QUICK_SIZES = (250, 500, 1000, 2000), (150, 250)
NOISES, QUICK_NOISES = (0.3, 1.0), (0.3,)
ROLLS, ROLLS_AT_2000 = 20, 10


def jobs(quick):
    return [
        ((n, noise), seed)
        for n in (QUICK_SIZES if quick else SIZES)
        for noise in (QUICK_NOISES if quick else NOISES)
        for seed in test_seeds(ROLLS_AT_2000 if n == 2000 else ROLLS, quick)
    ]


def run(data, seed, quick):
    n, noise = data
    shape = make("roll", n, noise, seed)
    start = time.perf_counter()
    result = unroll(shape.points)
    seconds = time.perf_counter() - start
    same = {"n": n, "noise": noise, "seed": seed, "answer": result.answer, "seconds": seconds}

    rows = [
        line(result.plain, shape) | same | {"graph": "plain"},
        line(result.chosen, shape) | same | {"graph": "chosen"},
    ]
    del result  # its matrices are not needed any more
    D = distances(shape.points)
    for k in KS:
        truth = measure(D, k, "truth", *without_wrong(D, shape.ways, k))
        rows.append(line(truth, shape) | same | {"graph": "truth"})
    return {"size.csv": table(FILES["size.csv"], rows)}
