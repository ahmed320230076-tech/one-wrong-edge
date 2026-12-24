"""Was the roll of the lab notebook lucky? And how good is the usual graph with the best k?

One job is one roll (500 points; unroll's roll draws the same numbers as scikit-learn's
make_swiss_roll) with the plain graph for many k. The notebook's noise is 0.03. The other noise
levels are those of repair.py: there, the best of these k is the opponent of the repaired graph.
"""

import repair
from common import NOTEBOOK_SEED, N, make, table, test_seeds
from unroll.graph import count, distances, join, pieces, plain, ways, wrong_edges
from unroll.maps import flat_map, map_error, misfit

NAME = "luck"
FILES = {"luck.csv": "noise seed k wrong pieces map_error misfit".split()}
NOTEBOOK_NOISE = 0.03
KS, QUICK_KS = (5, 6, 7, 8, 9, 10, 12, 15, 20, 30), (8, 10)
ROLLS, QUICK_N = 100, repair.QUICK_N


def noises(quick):
    return NOTEBOOK_NOISE, *(repair.QUICK_NOISES if quick else repair.NOISES)


def jobs(quick):
    # The notebook's roll comes on top of the test rolls; its lines carry its own seed.
    rolls = [(noise, seed) for noise in noises(quick) for seed in test_seeds(ROLLS, quick)]
    return [(NOTEBOOK_NOISE, NOTEBOOK_SEED), *rolls]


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
