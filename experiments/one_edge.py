"""How much does one wrong edge cost?

One job is one test roll: take all wrong edges out of its graph, then put back 1, 2, 4 and 8 of
the wrong edges that a plain graph really makes, and watch the map.
"""

import numpy as np

from common import N, make, measure, table, test_seeds, without_wrong
from unroll.graph import count, distances, plain, wrong_edges
from unroll.maps import map_error

NAME, TAG = "one_edge", 1
FILES = {
    "one_edge.csv": (
        "seed added from_k edges wrong map_error misfit share_of_pairs length true_way".split()
    )
}
NOISE, K = 0.03, 10
ADDED, QUICK_ADDED = (1, 2, 4, 8), (1, 4)
ROLLS = 100


def jobs(quick):
    return [("roll", seed) for seed in test_seeds(ROLLS, quick)]


def wrong_pairs(D, T, most):
    """The wrong edges of the plain graph with k = 10, or with k = 12 if those are too few."""
    for k in (K, 12):
        pairs = np.argwhere(np.triu(wrong_edges(plain(D, k), D, T)))
        if len(pairs) >= most:
            break
    return pairs, k


def run(data, seed, quick):
    added = QUICK_ADDED if quick else ADDED
    shape = make(data, N, NOISE, seed)
    D, T = distances(shape.points), shape.ways
    clean, links = without_wrong(D, T, K)
    pairs, from_k = wrong_pairs(D, T, max(added))
    # In a random order; the first 1, 2, 4, 8 of them, so that each set holds the one before.
    pairs = np.random.default_rng([TAG, seed]).permutation(pairs)
    i, j = pairs[0]

    before = measure(D, K, "truth", clean, links)
    rows = []
    for number in (0, *added):
        if number > len(pairs):
            break
        edges = clean.copy()
        a, b = pairs[:number].T
        edges[a, b] = edges[b, a] = True
        graph = measure(D, K, "truth", edges) if number else before
        # An added edge can only make ways shorter, so the ways that use one are those that did.
        shorter = np.triu(graph.W < before.W - 1e-9, 1)
        rows.append(
            {
                "seed": seed,
                "added": number,
                "from_k": from_k,
                "edges": count(edges),
                "wrong": count(wrong_edges(edges, D, T)),
                "map_error": map_error(graph.map, shape.flat),
                "misfit": graph.misfit,
                "share_of_pairs": float(shorter.sum()) / (N * (N - 1) / 2),
                "length": float(D[i, j]) if number else None,
                "true_way": float(T[i, j]) if number else None,
            }
        )
    return {"one_edge.csv": table(FILES["one_edge.csv"], rows)}
