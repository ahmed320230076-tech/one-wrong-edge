"""Run the experiments and write their CSV files.

python experiments/run.py [--only luck,repair] [--quick] [--out FOLDER] [--processes 4]

Every experiment module has: NAME, FILES (file name: column names), jobs(quick), which lists the
(data, seed) pairs, and run(data, seed, quick), which returns the rows of each file.
"""

import argparse
import importlib
import json
import multiprocessing
import os
import platform
import signal
import sys
import time
import traceback
from importlib import metadata
from pathlib import Path

# One thread for each process. This must happen before numpy is imported, so this file imports
# nothing that uses numpy at the top. The worker processes inherit these.
for variable in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMBA_NUM_THREADS",
):
    os.environ[variable] = "1"

PROJECT = Path(__file__).resolve().parent.parent
# size is last: it measures time, so nothing may run beside it.
EXPERIMENTS = (
    "one_edge",
    "luck",
    "repair",
    "limits",
    "trust",
    "simple",
    "shapes",
    "methods",
    "digits",
    "size",
)


class JobFailed(Exception):
    """The message names the experiment, the data and the seed."""


def run_job(job):
    """In a worker: one job. Returns its number, too, so that the rows can be put in order."""
    number, name, data, seed, quick = job
    try:
        return number, importlib.import_module(name).run(data, seed, quick)
    except Exception as error:
        raise JobFailed(
            f"{name} failed for data {data}, seed {seed}: "
            f"{type(error).__name__}: {error}\n{traceback.format_exc()}"
        ) from None


def ignore_ctrl_c():
    """In a worker: Ctrl+C is for the main process, which then stops the workers."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def start_workers(processes):
    """New worker processes, each started fresh ("spawn"), as Windows always does it.

    Up to Python 3.13, Linux copies the running process instead. If that process has used several
    threads before, the copy can wait for ever.
    """
    context = multiprocessing.get_context("spawn")
    return context.Pool(processes, initializer=ignore_ctrl_c)


def finished(jobs, pool):
    """Yield (number, result) of each job as it finishes."""
    if pool is None:  # here, in this process
        yield from map(run_job, jobs)
        return
    coming = pool.imap_unordered(run_job, jobs, chunksize=1)
    left = len(jobs)
    while left:
        try:
            yield coming.next(timeout=1)  # a short wait lets Ctrl+C through
            left -= 1
        except multiprocessing.TimeoutError:
            pass


def run_experiment(name, quick, pool):
    """All jobs of one experiment. Returns the rows of each of its files, in job order."""
    module = importlib.import_module(name)
    jobs = [(i, name, *job, quick) for i, job in enumerate(module.jobs(quick))]
    print(f"{name}: {len(jobs)} jobs", flush=True)
    results = [None] * len(jobs)
    start, shown = time.perf_counter(), 0
    for done, (number, result) in enumerate(finished(jobs, pool), 1):
        results[number] = result
        step = 20 * done // len(jobs)  # a line for every 5%
        if step > shown:
            shown = step
            seconds = time.perf_counter() - start
            print(f"{name}: {done}/{len(jobs)} jobs, {seconds:.0f} s", flush=True)
    return {file: [row for result in results for row in result[file]] for file in module.FILES}


def cell(value):
    if value is None:
        return ""
    if isinstance(value, float):  # numpy's float64 is a float, too
        # A misfit can be far below 0.000001; "0.000000" would lose it.
        return f"{value:.6e}" if 0 < abs(value) < 1e-4 else f"{value:.6f}"
    return str(value)


def write_files(folder, name, tables):
    """Write every file beside the old one first, then swap: no half-written results."""
    columns = importlib.import_module(name).FILES
    for file, rows in tables.items():
        lines = [",".join(columns[file])]
        for row in rows:
            if len(row) != len(columns[file]):
                raise ValueError(f"{file}: a row has {len(row)} values: {row}")
            lines.append(",".join(cell(value) for value in row))
        text = "\n".join(lines) + "\n"
        (folder / (file + ".new")).write_text(text, encoding="utf-8", newline="\n")
    for file in tables:
        os.replace(folder / (file + ".new"), folder / file)


def version(package):
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return "not installed"


def note_setup(folder, name, options):
    """Add this experiment to setup.json; the entries of the others stay."""
    import unroll

    path = folder / "setup.json"
    setup = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    packages = ("numpy", "scipy", "scikit-learn", "umap-learn")
    setup[name] = (
        options
        | {package: version(package) for package in packages}
        | {
            "unroll": unroll.__version__,
            "python": platform.python_version(),
            "system": platform.system(),
            "processor": platform.processor(),
            "cores": os.cpu_count(),
        }
    )
    text = json.dumps(setup, indent=1, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def parse(argv):
    parser = argparse.ArgumentParser(description="Run the experiments.")
    parser.add_argument("--only", help="names separated by commas: " + ", ".join(EXPERIMENTS))
    parser.add_argument("--quick", action="store_true", help="a small trial run, about a minute")
    parser.add_argument("--out", help="folder for the results")
    parser.add_argument("--processes", type=int, default=4)
    args = parser.parse_args(argv)
    wanted = args.only.split(",") if args.only else EXPERIMENTS
    unknown = [name for name in wanted if name not in EXPERIMENTS]
    if unknown:
        parser.error(f"unknown experiment: {', '.join(unknown)}")
    if args.processes < 1:
        parser.error("--processes must be at least 1")
    args.names = [name for name in EXPERIMENTS if name in wanted]
    args.out = Path(args.out or PROJECT / ("results_quick" if args.quick else "results"))
    return args


def main(argv=None):
    """Exit code 0, 1 if a job failed, 130 after Ctrl+C."""
    args = parse(argv)
    # The workers import the experiments and the package from the same places as we do.
    for folder in (PROJECT / "src", PROJECT / "experiments"):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    args.out.mkdir(parents=True, exist_ok=True)
    pool = None  # the worker processes, started once for all experiments
    try:
        for name in args.names:
            processes = 1 if name == "size" else args.processes
            if processes == 1 and pool is not None:  # size: stop the workers, then measure
                pool.terminate()
                pool = None
            elif processes > 1 and pool is None:
                pool = start_workers(processes)
            start = time.perf_counter()
            tables = run_experiment(name, args.quick, pool)
            write_files(args.out, name, tables)
            seconds = round(time.perf_counter() - start, 1)
            options = {"quick": args.quick, "processes": processes, "seconds": seconds}
            note_setup(args.out, name, options)
            print(f"{name}: done in {seconds} s, written to {args.out.name}", flush=True)
    except JobFailed as error:
        print(f"{error}\nThe files of {name} were not changed.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print(f"\nStopped. The files of {name} were not changed.", file=sys.stderr)
        return 130
    finally:
        if pool is not None:
            pool.terminate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
