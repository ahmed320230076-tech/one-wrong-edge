"""What several experiments need: seeds, rolls, the lines that are saved, and the rule.

The true coordinates of a shape are used to measure a graph, never to choose one. The only
graph made with them is "the true wrong edges removed", which shows the best one can hope for.
"""

import numpy as np

from unroll.graph import count, join, plain, traffic, ways, wrong_edges
from unroll.maps import flat_map, map_error, misfit, way_error
from unroll.repair import FITS, KS, LIMITS, THREAD, Candidate, candidates
from unroll.shapes import SHAPES

N = 500  # points, unless an experiment says otherwise
NOTEBOOK_SEED = 42  # the roll of the lab notebook: shown beside the others, never mixed in
TEST_SEEDS = range(1000, 1100)  # nothing is chosen on these
TUNING_SEEDS = range(2000, 2050)  # the two limits are chosen on these, and nowhere else
QUICK_SEEDS = (3000, 3001)


def test_seeds(count, quick):
    return list(QUICK_SEEDS) if quick else list(TEST_SEEDS[:count])


def make(name, n, noise, seed):
    """One shape. The same name, size, noise and seed give the same points everywhere."""
    return SHAPES[name](n, noise, np.random.RandomState(seed))


def each_candidate(X, D, ks=KS, limits=LIMITS):
    """The candidates of unroll, one k at a time: each one holds two n x n matrices."""
    for k in ks:
        yield from candidates(X, D, ks=(k,), limits=limits)


def measure(D, k, repair, edges, links=0):
    """The map and the numbers of a graph that unroll itself does not make."""
    W, via = ways(D, edges, via=True)
    M = flat_map(W)
    return Candidate(k, repair, edges, W, M, misfit(W, M), links, float(traffic(W, via).max()))


def without_wrong(D, T, k):
    """The plain graph without its true wrong edges, and how many links held it together.

    If it falls into pieces, they are joined with right edges only, the shortest first.
    """
    edges = plain(D, k)
    kept = edges & ~wrong_edges(edges, D, T)
    # The definition of a wrong edge, asked of every pair that could become a link.
    i, j = np.triu_indices(len(D), 1)
    jumps = (T[i, j] > 2 * D[i, j]) & (T[i, j] - D[i, j] > np.median(D[edges]))
    i, j = i[~jumps], j[~jumps]
    order = np.argsort(D[i, j], kind="stable")
    whole = join(D, kept, np.column_stack([i[order], j[order]]))
    return whole, count(whole) - count(kept)


def line(candidate, shape):
    """What is saved about one graph. A shape without the truth leaves the errors empty."""
    flat, true = shape.flat, shape.ways
    return {
        "k": candidate.k,
        "repair": candidate.repair,
        "links": candidate.links,
        "misfit": candidate.misfit,
        "busiest": candidate.busiest,
        "trusted": int(candidate.trusted),
        "map_error": None if flat is None else map_error(candidate.map, flat),
        "way_error": None if true is None else way_error(candidate.W, true),
    }


def _order(row, fits, thread):
    """As in unroll: maps that can be trusted come first, then the smaller misfit."""
    misfit_, links, busiest = float(row["misfit"]), int(row["links"]), float(row["busiest"])
    trusted = misfit_ <= fits and links == 0 and busiest <= thread
    return not trusted, misfit_


def best_of(rows, fits=FITS, thread=THREAD):
    """The line that the rule prefers, and whether its map can be trusted.

    The values may be text, as they come from a CSV file.
    """
    best = min(rows, key=lambda row: _order(row, fits, thread))
    return best, not _order(best, fits, thread)[0]


def decide(rows, fits=FITS, thread=THREAD):
    """The rule of unroll on the lines of one run, with any limits. Returns (line, answer)."""
    usual, trusted = best_of([row for row in rows if row["repair"] == "plain"], fits, thread)
    if trusted:
        return usual, "fits"
    others = [row for row in rows if row["repair"] != "plain"]
    if others:
        repaired, trusted = best_of(others, fits, thread)
        if trusted:
            return repaired, "repaired"
    return usual, "no map"


def mark_choice(rows):
    """Add to the lines of one run: which is the usual map, which one the rule takes, its answer."""
    usual, _ = best_of([row for row in rows if row["repair"] == "plain"])
    chosen, answer = decide(rows)
    for row in rows:
        row.update(usual=int(row is usual), chosen=int(row is chosen), answer=answer)


def table(columns, rows):
    """Lines (dicts) as tuples in the order of the columns of their file."""
    return [tuple(row[column] for column in columns) for row in rows]
