"""Write fixtures.json: reference answers for unroll.js, calculated with numpy, scipy and
scikit-learn alone (not with the package of this project), so that two versions are compared.

    python web/make_files.py          write the file
    python web/make_files.py --check  exit with 1 if the file is not up to date
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, shortest_path
from scipy.spatial.distance import pdist, squareform
from sklearn.manifold import Isomap
from sklearn.neighbors import kneighbors_graph

WEB = Path(__file__).resolve().parent
POINTS = 80
NOISE = 0.05
NEIGHBOURS = (6, 10)
LIMITS = (45, 20)  # degrees of the plane checks
SEEDS = {"roll": (1, 3), "s": (1, 2), "bowl": (1, 2), "tube": (1, 2)}
ROWS = range(0, POINTS, 10)  # the ways from these points are kept, the file stays small


def place(name, u, v):
    """Points without noise, where they lie on the flat sheet (or None) and the true ways."""
    if name == "roll":
        t = 1.5 * np.pi * (1 + 2 * u)
        points = np.c_[t * np.cos(t), 21 * v, t * np.sin(t)]
        flat = np.c_[(t * np.sqrt(1 + t * t) + np.arcsinh(t)) / 2, 21 * v]
        return points, flat, squareform(pdist(flat))
    if name == "s":
        a = 3 * np.pi * (u - 0.5)
        points = np.c_[5 * np.sin(a), 10 * v, 5 * np.sign(a) * (np.cos(a) - 1)]
        flat = np.c_[5 * a, 10 * v]
        return points, flat, squareform(pdist(flat))
    if name == "bowl":
        side, turn = np.sqrt(1 - u * u), 2 * np.pi * v
        ball = np.c_[side * np.cos(turn), -u, side * np.sin(turn)]
        return 10 * ball, None, 10 * np.arccos(np.clip(ball @ ball.T, -1, 1))
    turn = 2 * np.pi * u
    points = np.c_[5 * np.cos(turn), 20 * v, 5 * np.sin(turn)]
    apart = np.abs(turn[:, None] - turn[None])
    apart = np.minimum(apart, 2 * np.pi - apart)
    height = points[:, 1]
    return points, None, np.hypot(5 * apart, height[:, None] - height[None])


def edge_list(matrix):
    return np.argwhere(np.triu(matrix, 1)).tolist()


def normals(points, edges, distance):
    """For each point the least used direction of the unit directions to its neighbours."""
    out = []
    for i in range(len(points)):
        near = np.flatnonzero(edges[i])
        if len(near) < 3:
            near = np.argsort(distance[i], kind="stable")[1:4]
        directions = points[near] - points[i]
        directions /= np.linalg.norm(directions, axis=1)[:, None]
        out.append(np.linalg.svd(directions, full_matrices=False)[2][2])
    return np.array(out)


def steepness(points, normal, i, j):
    direction = (points[j] - points[i]) / np.linalg.norm(points[j] - points[i])
    return max(abs(direction @ normal[i]), abs(direction @ normal[j]))


def plane_check(points, edges, distance, limit):
    """Three rounds of planes, then the removed edges join the pieces, least steep first."""
    candidates = edge_list(edges)
    # The first planes: the edges that one end counts among its 8 shortest.
    near = np.argsort(np.where(edges, distance, np.inf), axis=1, kind="stable")[:, :8]
    kept = np.zeros_like(edges)
    np.put_along_axis(kept, near, True, axis=1)
    kept = (kept | kept.T) & edges
    for _ in range(3):
        normal = normals(points, kept, distance)
        steep = [steepness(points, normal, i, j) for i, j in candidates]
        kept = np.zeros_like(edges)
        for (i, j), sine in zip(candidates, steep, strict=True):
            if sine <= np.sin(np.radians(limit)):
                kept[i, j] = kept[j, i] = True
    removed = [
        (sine, i, j) for (i, j), sine in zip(candidates, steep, strict=True) if not kept[i, j]
    ]
    for _, i, j in sorted(removed):
        label = connected_components(csr_matrix(kept), directed=False)[1]
        if label[i] != label[j]:
            kept[i, j] = kept[j, i] = True
    return kept


def rounded(values):
    return np.round(values, 10).tolist()


def graph_case(points, distance, k):
    isomap = Isomap(n_neighbors=k, n_components=2, eigen_solver="dense").fit(points)
    ways = isomap.dist_matrix_
    flat_map = isomap.embedding_.copy()
    flat_map *= np.sign(flat_map[np.abs(flat_map).argmax(axis=0), [0, 1]])
    pairs = np.triu_indices(len(points), 1)
    r = np.corrcoef(ways[pairs], pdist(flat_map))[0, 1]

    chose = kneighbors_graph(points, k).toarray().astype(bool)
    edges = chose | chose.T
    # scikit-learn links pieces in its own way: the cases must not need that.
    assert connected_components(csr_matrix(edges), directed=False)[0] == 1
    own = shortest_path(csr_matrix(np.where(edges, distance, 0)), directed=False)
    assert np.allclose(own, ways)
    return {
        "k": k,
        "plain": edge_list(edges),
        "mutual": edge_list(chose & chose.T),
        "ways": rounded(ways[list(ROWS)]),
        "map": rounded(flat_map),
        "misfit": rounded(1 - r * r),
        "normals": rounded(normals(points, edges, distance)[:6]),
        "planes": {
            str(limit): edge_list(plane_check(points, edges, distance, limit)) for limit in LIMITS
        },
    }


def case(name, seed):
    rng = np.random.default_rng(seed)
    u, v = np.round(rng.random((2, POINTS)), 6)
    clean, flat, truth = place(name, u, v)
    points = np.round(clean + NOISE * rng.standard_normal(clean.shape), 6)
    distance = squareform(pdist(points))
    return {
        "shape": name,
        "seed": seed,
        "u": u.tolist(),
        "v": v.tolist(),
        "clean": rounded(clean),
        "flat": None if flat is None else rounded(flat),
        "truth": rounded(truth[list(ROWS)]),
        "points": points.tolist(),
        "graphs": [graph_case(points, distance, k) for k in NEIGHBOURS],
    }


def fixtures():
    cases = [case(name, seed) for name, seeds in SEEDS.items() for seed in seeds]
    return {"rows": list(ROWS), "cases": cases}


def same(old, new):
    """Equal up to the last digits, which may differ from one computer to another."""
    if isinstance(new, dict):
        return (
            isinstance(old, dict)
            and old.keys() == new.keys()
            and all(same(old[k], new[k]) for k in new)
        )
    if isinstance(new, list):
        return isinstance(old, list) and len(old) == len(new) and all(map(same, old, new))
    if isinstance(new, float):
        return isinstance(old, (int, float)) and abs(old - new) <= 1e-8 * max(1, abs(new))
    return old == new


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only say whether the file is current")
    check = parser.parse_args(arguments).check

    path = WEB / "fixtures.json"
    data = fixtures()
    if not check:
        text = json.dumps(data, separators=(",", ":")) + "\n"
        path.write_text(text, encoding="utf-8", newline="\n")
        print("wrote fixtures.json")
        return 0
    if path.is_file() and same(json.loads(path.read_text(encoding="utf-8")), data):
        print("fixtures.json is up to date")
        return 0
    print("fixtures.json is not up to date: run python web/make_files.py")
    return 1


if __name__ == "__main__":
    sys.exit(main())
