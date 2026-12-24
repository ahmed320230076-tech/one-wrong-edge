"""Which repair helps, and at how much noise?

One job is one test roll at one noise level: the 15 candidates of unroll (plain with k = 8 is the
notebook's setting), the true wrong edges removed, and on the first rolls "cut the busiest edge".
"""

from common import (
    TEST_SEEDS,
    N,
    each_candidate,
    line,
    make,
    mark_choice,
    measure,
    table,
    test_seeds,
    without_wrong,
)
from unroll.graph import count, distances, wrong_edges
from unroll.repair import KS, cut_busiest

NAME = "repair"
FILES = {
    "repair.csv": (
        "noise seed k repair links misfit busiest trusted map_error way_error wrong_left "
        "right_removed edges usual chosen answer".split()
    )
}
NOISES, QUICK_NOISES = (0.0, 0.1, 0.3, 0.5, 1.0), (0.1, 0.5)
ROLLS, QUICK_N = 100, 250
CUT_KS, CUT_ROLLS = (8, 12), 30  # cutting is slow: fewer graphs on fewer rolls
MOST_CUTS = 40


def jobs(quick):
    noises = QUICK_NOISES if quick else NOISES
    return [(noise, seed) for noise in noises for seed in test_seeds(ROLLS, quick)]


def run(noise, seed, quick):
    shape = make("roll", QUICK_N if quick else N, noise, seed)
    D, T = distances(shape.points), shape.ways
    plains = {}  # k: the plain graph, against which removed edges are counted

    def saved(candidate):
        edges = candidate.edges
        if candidate.repair == "plain":
            plains[candidate.k] = edges
        usual = plains[candidate.k]
        right = usual & ~wrong_edges(usual, D, T)
        return line(candidate, shape) | {
            "noise": noise,
            "seed": seed,
            "wrong_left": count(wrong_edges(edges, D, T)),
            "right_removed": count(right & ~edges),
            "edges": count(edges),
        }

    rows = [saved(candidate) for candidate in each_candidate(shape.points, D)]
    mark_choice(rows)  # over the 15 candidates only, as unroll does

    others = [measure(D, k, "truth", *without_wrong(D, T, k)) for k in KS]
    if quick or seed in TEST_SEEDS[:CUT_ROLLS]:
        for k in CUT_KS:
            start = next(row for row in rows if row["k"] == k and row["repair"] == "plain")
            edges = cut_busiest(D, plains[k], MOST_CUTS)
            others.append(measure(D, k, "cut", edges, start["links"]))
    for candidate in others:
        rows.append(saved(candidate) | {"usual": 0, "chosen": 0, "answer": rows[0]["answer"]})
    return {"repair.csv": table(FILES["repair.csv"], rows)}
