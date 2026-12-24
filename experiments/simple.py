"""Is there something simpler? Three simple ways to make a graph, each with many settings.

usual    every point is joined to its nearest neighbours: the opponent of the repaired graph
both     the same, but both ends must choose each other
radius   two points are joined when they are closer than a radius

One job is one shape: the rolls of repair.py and the runs of trust.py. Every way follows the rule
of unroll, with the same limits. They were chosen for unroll, not for these ways. Of each way only
the graph with the smallest misfit is saved, and the one that the rule takes.
"""

import numpy as np
from scipy.sparse.csgraph import minimum_spanning_tree

import repair
import trust
from common import N, make, table
from unroll.graph import count, distances, join, nearest, traffic, ways
from unroll.maps import flat_map, map_error, misfit
from unroll.repair import FITS, THREAD

NAME = "simple"
FILES = {
    "simple.csv": (
        "shape n noise seed way setting links misfit busiest trusted map_error smallest "
        "chosen".split()
    )
}
KS, QUICK_KS = tuple(range(2, 25)), (6, 8, 10)
# Times the smallest radius that holds all points together. With less the graph is in pieces.
RADII, QUICK_RADII = tuple(tenths / 10 for tenths in range(5, 21)), (1.0, 1.5)


def jobs(quick):
    n = repair.QUICK_N if quick else N
    rolls = [(("roll", n, noise), seed) for noise, seed in repair.jobs(quick)]
    return list(dict.fromkeys(rolls + trust.jobs(quick)))  # some runs are in both


def graphs(D, quick=False):
    """(way, setting, edges) of every graph, before its pieces are joined."""
    for k in QUICK_KS if quick else KS:
        marks = nearest(D, k)
        yield "usual", k, marks | marks.T
        yield "both", k, marks & marks.T
    reach = minimum_spanning_tree(D).max()
    for times in QUICK_RADII if quick else RADII:
        near = D <= times * reach
        np.fill_diagonal(near, False)
        yield "radius", times, near


def judged(D, shape, edges):
    """The numbers of one graph. The truth is used for the map error only."""
    whole = join(D, edges)  # a map needs a way between any two points
    links = count(whole) - count(edges)
    W, via = ways(D, whole, via=True)
    M = flat_map(W)
    value = misfit(W, M)
    fits = value <= FITS and links == 0
    # To find the busiest edge takes as long as all the rest, so only where it matters.
    busiest = float(traffic(W, via).max()) if fits else None
    return {
        "links": links,
        "misfit": value,
        "busiest": busiest,
        "trusted": int(fits and busiest <= THREAD),
        "map_error": None if shape.flat is None else map_error(M, shape.flat),
    }


def picked(rows):
    """Of the graphs of one way: the smallest misfit, and the one that the rule takes."""
    smallest = min(rows, key=lambda row: row["misfit"])
    chosen = min(rows, key=lambda row: (not row["trusted"], row["misfit"]))
    for row in rows:
        row.update(smallest=int(row is smallest), chosen=int(row is chosen))
    return [row for row in rows if row["smallest"] or row["chosen"]]


def run(data, seed, quick):
    name, n, noise = data
    shape = make(name, n, noise, seed)
    D = distances(shape.points)
    same = {"shape": name, "n": n, "noise": noise, "seed": seed}
    found = {}
    for way, setting, edges in graphs(D, quick):
        row = same | {"way": way, "setting": setting} | judged(D, shape, edges)
        found.setdefault(way, []).append(row)
    rows = [row for of_way in found.values() for row in picked(of_way)]
    return {"simple.csv": table(FILES["simple.csv"], rows)}
