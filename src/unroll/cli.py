"""The command line: unroll data.csv, or unroll demo roll."""

import argparse
import sys
from pathlib import Path

import numpy as np

from .graph import distances
from .repair import unroll
from .report import save_picture, summary, truth_line
from .shapes import SHAPES
from .table import FEWEST_ROWS, Problem, read_csv, save_csv

MOST_ROWS = 5000  # memory grows with the square of the rows
SLOW = 800  # from this many points on, ask for patience


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Problem(f"{message} (see --help)")


def _file_parser():
    parser = _Parser(
        prog="unroll",
        description="Make a flat map of the rows of a CSV file, and say whether to trust it.",
        epilog="To try it on made-up data: unroll demo roll (see unroll demo --help).",
        allow_abbrev=False,
    )
    add = parser.add_argument
    add("file", help="CSV file: a line of column names, then numbers")
    add("--color", metavar="COLUMN", help="column used only to colour the map")
    add("--ignore", metavar="COLUMN", action="append", default=[], help="leave this column out")
    add("--out", metavar="map.csv", help="write the map; 'row' is the line in your file")
    add("--picture", metavar="map.png", help="draw the map")
    add("--dims", type=int, default=2, help="dimensions of the map (default 2)")
    add("--scale", action="store_true", help="divide every column by its standard deviation")
    add("--sample", type=int, default=1500, help="use at most this many rows (default 1500)")
    add("--seed", type=int, default=0, help="for drawing the sample (default 0)")
    return parser


def _demo_parser():
    parser = _Parser(prog="unroll demo", description="Run on made-up data with a known truth.")
    add = parser.add_argument
    add("shape", choices=list(SHAPES))
    add("--points", type=int, default=500, help="default 500")
    add("--noise", type=float, help="default 0.1 (0 for pictures, whose values are 0 to 1)")
    add("--seed", type=int, default=0)
    add("--picture", metavar="map.png", help="draw the map")
    return parser


def _check_targets(source, out, picture):
    """Before the long calculation: can the results be written at the end?"""
    files = [Path(name).resolve() for name in (source, out, picture) if name is not None]
    if len(set(files)) < len(files):
        raise Problem("the data, the map and the picture must be three different files")
    for target in (out, picture):
        if target is None:
            continue
        if not Path(target).resolve().parent.is_dir():
            raise Problem(f"the folder for '{target}' does not exist")
        if Path(target).is_dir():
            raise Problem(f"'{target}' is a folder, not a file name")
    if picture is not None and Path(picture).suffix.lower() != ".png":
        raise Problem(f"the picture is written as PNG: give a name ending in .png, not '{picture}'")


def _write(function, path, *args):
    try:
        function(path, *args)
    except OSError as error:
        raise Problem(f"cannot write '{path}': {error.strerror}") from None
    print(f"Written: {path}")


def _sample(n, size, seed):
    """Which rows to use: all, or `size` of them drawn at random, in the order of the file."""
    if min(n, size) > MOST_ROWS:
        raise Problem(
            f"more than {MOST_ROWS:,d} rows need too much memory: use --sample {MOST_ROWS} or less"
        )
    if n <= size:
        return np.arange(n)
    return np.sort(np.random.default_rng(seed).choice(n, size, replace=False))


def _prepare(X, scale):
    """Scale the columns if asked; point out when that might be wanted."""
    # The computed spread of a constant column may be a little above 0, and that of a column of
    # tiny numbers may be 0. Both count as constant.
    varies = (np.ptp(X, axis=0) > 0) & (X.std(axis=0) > 0)
    spread = np.where(varies, X.std(axis=0), 1)
    if scale:
        return X / spread
    if varies.any() and spread[varies].max() > 10 * spread[varies].min():
        print(
            "Note: one column varies more than 10 times as much as another and will dominate.\n"
            "      --scale divides every column by its standard deviation."
        )
    return X


def _unroll(X, dims=2):
    if distances(X).max() < 1e-100:  # their squares are 0 for the computer
        raise Problem("all points are equal (or too close to measure), there is nothing to map")
    if len(X) >= SLOW:
        print("Comparing 15 graphs. With this many points it takes a while.", flush=True)
    return unroll(X, dims)


def _run_file(args):
    if args.dims < 1:
        raise Problem("--dims must be at least 1")
    if args.sample < FEWEST_ROWS:
        raise Problem(f"--sample must be at least {FEWEST_ROWS}")
    if args.seed < 0:
        raise Problem("--seed must be 0 or more")
    _check_targets(args.file, args.out, args.picture)
    names, X, color, lines = read_csv(args.file, args.color, args.ignore)
    rows = _sample(len(X), args.sample, args.seed)
    print(f"{len(X):,d} points, {len(names)} column{'s' if len(names) > 1 else ''}")
    if len(rows) < len(X):
        print(f"{len(rows):,d} of them are used, drawn at random (--sample, --seed {args.seed}).")
        X, lines = X[rows], [lines[i] for i in rows]
        color = None if color is None else [color[i] for i in rows]
    if args.dims >= len(X):
        raise Problem("--dims must be smaller than the number of points")
    X = _prepare(X, args.scale)
    result = _unroll(X, args.dims)
    print()
    print("\n".join(summary(X, result)))
    M = result.chosen.map
    if args.out:
        _write(save_csv, args.out, M, lines, args.color, color)
    if args.picture:
        if args.dims > 2:
            print(
                f"Note: the picture shows 2 of the {args.dims} dimensions: distances look shorter."
            )
        _write(save_picture, args.picture, M, color, args.color)


def _run_demo(args):
    if not FEWEST_ROWS <= args.points <= MOST_ROWS:
        raise Problem(f"--points must be from {FEWEST_ROWS} to {MOST_ROWS}")
    noise = args.noise
    if noise is None:
        noise = 0.0 if args.shape == "pictures" else 0.1
    if not 0 <= noise < 1e6:
        raise Problem("--noise must be 0 or more, and below 1,000,000")
    if not 0 <= args.seed < 2**32:
        raise Problem("--seed must be from 0 to 4294967295")
    _check_targets(None, None, args.picture)
    shape = SHAPES[args.shape](args.points, noise, np.random.RandomState(args.seed))
    X = shape.points
    print(
        f"demo {args.shape}: {len(X):,d} points, {X.shape[1]} columns, "
        f"noise {noise:g}, seed {args.seed}"
    )
    result = _unroll(X)
    print()
    print("\n".join(summary(X, result)))
    truth = truth_line(result, shape)
    if truth:
        print(truth)
    if args.picture:
        _write(save_picture, args.picture, result.chosen.map, shape.color)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    for stream in (sys.stdout, sys.stderr):  # a file name may hold letters the console lacks
        stream.reconfigure(errors="replace")
    try:
        if argv[:1] == ["demo"]:
            _run_demo(_demo_parser().parse_args(argv[1:]))
        else:
            _run_file(_file_parser().parse_args(argv))
    except Problem as problem:
        print(f"unroll: {problem}", file=sys.stderr)
        return 2
    except MemoryError:
        print("unroll: not enough memory: use fewer rows (--sample)", file=sys.stderr)
        return 2
    return 0
