"""Was the roll of the lab notebook lucky?

One job is one roll with the noise of the notebook (500 points; unroll's roll draws the same
numbers as scikit-learn's make_swiss_roll) and its usual graph with many numbers of neighbours.
"""

import simple
from common import NOTEBOOK_SEED, N, make, table, test_seeds
from unroll.graph import count, distances, join, pieces, plain, ways, wrong_edges
from unroll.maps import flat_map, map_error, misfit

NAME = "luck"
FILES = {"luck.csv": "noise seed k wrong pieces map_error misfit".split()}
NOTEBOOK_NOISE = 0.03
KS, QUICK_KS = simple.KS, simple.QUICK_KS
ROLLS, QUICK_N = 100, 250


def jobs(quick):
    # The notebook's roll comes on top of the test rolls; its lines carry its own seed.
    return [(NOTEBOOK_NOISE, seed) for seed in (NOTEBOOK_SEED, *test_seeds(ROLLS, quick))]


def run(noise, seed, quick):
    shape = make("roll", QUICK_N if quick else N, noise, seed)
    D = distances(shape.points)
    rows = []
    for k in QUICK_KS if quick else KS:
        usual = plain(D, k)
        edges = join(D, usual)  # a map needs a way between any two points
        W = ways(D, edges)
        M = flat_map(W)
        rows.append(
            {
                "noise": noise,
                "seed": seed,
                "k": k,
                "wrong": count(wrong_edges(edges, D, shape.ways)),
                "pieces": int(pieces(usual).max()) + 1,  # before they were joined
                "map_error": map_error(M, shape.flat),
                "misfit": misfit(W, M),
            }
        )
    return {"luck.csv": table(FILES["luck.csv"], rows)}
