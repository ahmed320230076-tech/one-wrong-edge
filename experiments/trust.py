"""When can a map be trusted? The same runs as limits.py, on the test seeds.

Nothing is chosen here: the file shows how the two limits do on rolls that they never saw.
"""

from common import QUICK_SEEDS, TEST_SEEDS, table
from limits import COLUMNS, jobs_for, lines_of_run

NAME = "trust"
FILES = {"trust.csv": COLUMNS}
SEEDS = TEST_SEEDS[:50]
# Not the same two seeds as the quick run of limits: the two sets never mix.
QUICK_TRUST_SEEDS = tuple(seed + len(QUICK_SEEDS) for seed in QUICK_SEEDS)


def jobs(quick):
    return jobs_for(SEEDS, QUICK_TRUST_SEEDS, quick)


def run(data, seed, quick):
    return {"trust.csv": table(COLUMNS, lines_of_run(data, seed))}
