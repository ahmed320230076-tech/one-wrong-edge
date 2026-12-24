"""The second task of the lab: 1,000 handwritten digits, which have no flat truth.

One job is one sample of 1,000 digits, prepared as in the notebook (seed 42 is the notebook's
own sample). For unroll and for plain Isomap: the answer, and the misfit with 1 to 10 dimensions.
"""

import numpy as np
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from common import NOTEBOOK_SEED, table, test_seeds
from unroll.graph import distances, join, plain, ways
from unroll.maps import continuity, flat_map, misfit, trustworthiness
from unroll.repair import unroll

NAME = "digits"
FILES = {"digits.csv": "seed method k repair answer dims misfit trust continuity".split()}
SAMPLES = 5  # beside the notebook's own
N, QUICK_N = 1000, 200
ISOMAP_KS, QUICK_KS = (6, 8, 10, 15, 20, 30), (8,)
DIMS = 10


def jobs(quick):
    return [("digits", seed) for seed in [NOTEBOOK_SEED, *test_seeds(SAMPLES, quick)]]


def sample(n, seed):
    """n digits with the same share of each figure, constant pixels dropped, then standardised."""
    digits = load_digits()
    pixels, labels = digits.data, digits.target
    # The notebook first drops missing, repeated and invalid rows; this data set has none.
    everyone = np.arange(len(pixels))
    rows, _ = train_test_split(everyone, train_size=n, stratify=labels, random_state=seed)
    rows = np.sort(rows)
    chosen = pixels[rows]
    varies = chosen.min(axis=0) < chosen.max(axis=0)
    return StandardScaler().fit_transform(chosen[:, varies])


def run(data, seed, quick):
    X = sample(QUICK_N if quick else N, seed)
    D = distances(X)
    result = unroll(X)
    graphs = [("unroll", result.chosen.k, result.chosen.repair, result.answer, result.chosen.W)]
    for k in QUICK_KS if quick else ISOMAP_KS:
        graphs.append(("isomap", k, "plain", None, ways(D, join(D, plain(D, k)))))

    rows = []
    for method, k, repair, answer, W in graphs:
        # The first d columns of the map with 10 dimensions are the map with d dimensions.
        M = flat_map(W, DIMS)
        for dims in range(1, DIMS + 1):
            rows.append(
                {
                    "seed": seed,
                    "method": method,
                    "k": k,
                    "repair": repair,
                    "answer": answer,
                    "dims": dims,
                    "misfit": misfit(W, M[:, :dims]),
                    "trust": trustworthiness(D, M[:, :dims], 10),
                    "continuity": continuity(D, M[:, :dims], 10),
                }
            )
    return {"digits.csv": table(FILES["digits.csv"], rows)}
