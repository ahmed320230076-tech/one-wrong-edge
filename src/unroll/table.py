"""Reading the data and writing the map, both as CSV files."""

import csv
from pathlib import Path

import numpy as np

FEWEST_ROWS = 30


class Problem(Exception):
    """Something the user can put right: shown as one line, exit code 2."""


def _column_names(header):
    for mark, name in ((";", "semicolons"), ("\t", "tabs")):
        if len(header) == 1 and mark in header[0]:
            raise Problem(
                f"the columns are separated by {name}; save the file with commas between "
                "columns and points in numbers"
            )
    names = [name.strip() for name in header]
    if all(_number(name) is not None for name in names):
        raise Problem("the first line must hold the column names, not numbers")
    for position, name in enumerate(names, start=1):
        if not name:
            raise Problem(
                f"column {position} has no name: delete it if it only counts the rows, "
                "or if every line ends with a comma"
            )
        if names.count(name) > 1:
            raise Problem(f"two columns are called '{name}': give one of them another name")
    return names


def _number(text):
    try:
        return float(text)
    except ValueError:
        return None


def _value(text, name, line):
    value = _number(text)
    where = f"line {line}, column '{name}'"
    if value is None:
        raise Problem(f"{where}: '{text}' is not a number (--ignore leaves a column out)")
    if not abs(value) < 1e100:  # also catches nan
        raise Problem(f"{where}: '{text}' cannot be used; fill in a number or delete the line")
    return value


def _rows(reader, names, numeric, color):
    values, colors, lines = [], [], []
    for row in reader:
        if not row:
            continue
        line = reader.line_num  # the real line, also after empty lines
        if len(row) != len(names):
            hint = " (1,5 counts as two: write 1.5)" if len(row) > len(names) else ""
            raise Problem(f"line {line}: columns expected: {len(names)}, found: {len(row)}{hint}")
        for name, text in zip(names, row):
            if not text.strip() and (name == color or name in numeric):
                raise Problem(f"line {line}, column '{name}': a value is missing")
        values.append([_value(row[names.index(n)].strip(), n, line) for n in numeric])
        if color:
            colors.append(row[names.index(color)].strip())
        lines.append(line)
    return values, colors, lines


def read_csv(path, color=None, ignore=()):
    """The numbers of a CSV file: (column names, X, color values or None, line numbers)."""
    if Path(path).is_dir():
        raise Problem(f"'{path}' is a folder, not a file")
    try:
        with open(path, newline="", encoding="utf-8-sig") as file:  # -sig drops the mark
            reader = csv.reader(file)
            header = next((row for row in reader if row), None)
            if header is None:
                raise Problem("the file is empty")
            names = _column_names(header)
            for wanted in [*ignore, color]:
                if wanted is not None and wanted not in names:
                    raise Problem(f"there is no column '{wanted}'; there are: {', '.join(names)}")
            numeric = [n for n in names if n != color and n not in ignore]
            if not numeric:
                raise Problem("no column is left to make the map from")
            values, colors, lines = _rows(reader, names, numeric, color)
    except FileNotFoundError:
        raise Problem(f"there is no file '{path}'") from None
    except UnicodeDecodeError:
        raise Problem("the file is not UTF-8 text; save it as 'CSV UTF-8'") from None
    except (OSError, csv.Error) as error:
        raise Problem(f"cannot read '{path}': {error}") from None
    if len(values) < FEWEST_ROWS:
        raise Problem(f"at least {FEWEST_ROWS} rows are needed, the file has {len(values)}")
    return numeric, np.array(values), colors if color else None, lines


def save_csv(path, M, lines, color_name=None, color=None):
    """One row per point: its place on the map, its color value and its line in the input file."""
    axes = ["x", "y", "z"] + [f"x{i}" for i in range(4, M.shape[1] + 1)]
    header = axes[: M.shape[1]]
    if color is not None:
        header.append("color" if color_name in header + ["row"] else color_name)
    header.append("row")
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(header)
        for i, place in enumerate(M):
            extra = [] if color is None else [color[i]]
            writer.writerow([f"{v:.6g}" for v in place] + extra + [lines[i]])
