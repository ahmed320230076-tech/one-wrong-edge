"""Was the roll of the lab notebook lucky?

One job is one roll, made as in the notebook (500 points, noise 0.03; unroll's roll draws the
same numbers as scikit-learn's make_swiss_roll), with the plain graph for many k.
"""

from common import NOTEBOOK_SEED, N, make, table, test_seeds
from unroll.graph import count, distances, join, pieces, plain, ways, wrong_edges
from unroll.maps import flat_map, map_error, misfit

NAME = "luck"
FILES = {"luck.csv": "seed k wrong pieces map_error misfit".split()}
NOISE = 0.03
KS, QUICK_KS = (5, 6, 7, 8, 9, 10, 12, 15, 20, 30), (8, 10)
ROLLS = 100


def jobs(quick):
    # The notebook's roll comes on top of the test rolls; its lines carry its own seed.
    return [("roll", seed) for seed in [NOTEBOOK_SEED, *test_seeds(ROLLS, quick)]]


def run(data, seed, quick):
    shape = make(data, N, NOISE, seed)
    D = distances(shape.points)
    rows = []
    for k in QUICK_KS if quick else KS:
        usual = plain(D, k)
        edges = join(D, usual)  # a map needs a way between any two points
        W = ways(D, edges)
        M = flat_map(W)
        rows.append(
            {
                "seed": seed,
                "k": k,
                "wrong": count(wrong_edges(edges, D, shape.ways)),
                "pieces": int(pieces(usual).max()) + 1,  # before they were joined
                "map_error": map_error(M, shape.flat),
                "misfit": misfit(W, M),
            }
        )
    return {"luck.csv": table(FILES["luck.csv"], rows)}
