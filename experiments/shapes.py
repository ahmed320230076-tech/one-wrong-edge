"""What does the tool answer for other shapes, and does it ever make one worse?

One job is one shape with one test seed: the 15 candidates of unroll and the rule. For the
pictures there is no sheet; instead, how well can the two hidden angles be read from the map?
"""

import numpy as np

from common import N, each_candidate, line, make, mark_choice, table, test_seeds
from unroll.graph import count, distances

NAME = "shapes"
FILES = {
    "shapes.csv": (
        "shape noise seed k repair links misfit busiest trusted map_error way_error edges_removed "
        "r2_turn r2_tilt usual chosen answer".split()
    )
}
# Shape and noise. The pictures come twice: 0.05 is little for one pixel, but every picture
# has 400 of them, and the noise of all of them counts in the distance between two pictures.
KINDS = (
    ("roll", 0.1),
    ("s", 0.1),
    ("bowl", 0.1),
    ("tube", 0.1),
    ("window", 0.1),
    ("pictures", 0.0),
    ("pictures", 0.05),
)
SEEDS, QUICK_N = 50, 200


def jobs(quick):
    return [(kind, seed) for kind in KINDS for seed in test_seeds(SEEDS, quick)]


def r_squared(M, values):
    """R2 of the straight-line fit values = a + b * x + c * y from the places (x, y) on the map."""
    columns = np.column_stack([np.ones(len(M)), M])
    fitted = columns @ np.linalg.lstsq(columns, values, rcond=None)[0]
    return float(1 - np.sum((values - fitted) ** 2) / np.sum((values - values.mean()) ** 2))


def run(data, seed, quick):
    name, noise = data
    shape = make(name, QUICK_N if quick else N, noise, seed)
    D = distances(shape.points)
    rows, plains = [], {}
    for candidate in each_candidate(shape.points, D):
        if candidate.repair == "plain":
            plains[candidate.k] = candidate.edges
        hidden = shape.hidden
        rows.append(
            line(candidate, shape)
            | {
                "shape": name,
                "noise": noise,
                "seed": seed,
                "edges_removed": count(plains[candidate.k] & ~candidate.edges),
                "r2_turn": None if hidden is None else r_squared(candidate.map, hidden[:, 0]),
                "r2_tilt": None if hidden is None else r_squared(candidate.map, hidden[:, 1]),
            }
        )
    mark_choice(rows)
    return {"shapes.csv": table(FILES["shapes.csv"], rows)}
