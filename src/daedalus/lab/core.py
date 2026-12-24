"""One shape for every team tool: typed inputs in, a report of numbers, tables and charts out."""

from __future__ import annotations

import csv
import io
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Literal, TypedDict

Kind = Literal["number", "slider", "text", "select", "csv", "design"]
MAX_CSV_CHARS = 200_000
MAX_ROWS = 2000


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    kind: Kind = "number"
    default: float | str = ""
    unit: str = ""
    min: float | None = None
    max: float | None = None
    options: tuple[str, ...] = ()
    # CSV header names; a trailing "$" marks text, a trailing "?" allows blank cells.
    columns: tuple[str, ...] = ()
    help: str = ""


class Stat(TypedDict):
    label: str
    value: str
    unit: str
    proof: str
    tone: str


class Table(TypedDict):
    title: str
    columns: list[str]
    rows: list[list[str]]


class Series(TypedDict):
    name: str
    type: str
    points: list[list[float]]


class Chart(TypedDict):
    title: str
    x: str
    y: str
    series: list[Series]


class Report(TypedDict):
    empty: str | None
    provenance: str
    stats: list[Stat]
    tables: list[Table]
    charts: list[Chart]
    notes: list[str]
    # Candidate for the Pit Wall's "build this design" control, when a tool picks a shape.
    build_unit: list[float] | None


Row = dict[str, float | str]
Values = dict[str, float | str | list[Row]]


@dataclass(frozen=True)
class Tool:
    id: str
    group: str
    title: str
    about: str
    run: Callable[[Values], Report]
    fields: tuple[Field, ...] = field(default_factory=tuple)
    # Something the Save button does beyond keeping the inputs.
    on_save: Callable[[Values], None] | None = None


def report(
    provenance: str,
    stats: Sequence[Stat] = (),
    tables: Sequence[Table] = (),
    charts: Sequence[Chart] = (),
    notes: Sequence[str] = (),
    build_unit: list[float] | None = None,
) -> Report:
    return Report(
        empty=None,
        provenance=provenance,
        stats=list(stats),
        tables=list(tables),
        charts=list(charts),
        notes=list(notes),
        build_unit=build_unit,
    )


def empty(message: str, notes: Sequence[str] = ()) -> Report:
    result = report("measured", notes=notes)
    result["empty"] = message
    return result


def fmt(value: float | None, digits: int = 3) -> str:
    if value is None or not math.isfinite(value):
        return "—"
    return f"{value:.{digits}f}"


def stat(label: str, value: str, unit: str = "", proof: str = "", tone: str = "") -> Stat:
    return Stat(label=label, value=value, unit=unit, proof=proof, tone=tone)


def table(title: str, columns: Sequence[str], rows: Sequence[Sequence[str]]) -> Table:
    return Table(title=title, columns=list(columns), rows=[list(r) for r in rows])


def series(name: str, x: Sequence[float], y: Sequence[float], kind: str = "line") -> Series:
    points = [
        [float(a), float(b)]
        for a, b in zip(x, y, strict=True)
        if math.isfinite(a) and math.isfinite(b)
    ]
    return Series(name=name, type=kind, points=points[:: max(1, len(points) // MAX_ROWS)])


def chart(title: str, x: str, y: str, *lines: Series) -> Chart:
    return Chart(title=title, x=x, y=y, series=list(lines))


def parse_csv(text: str, columns: Sequence[str]) -> list[Row]:
    """Rows of the named columns; blank optional numbers become NaN."""
    if len(text) > MAX_CSV_CHARS:
        raise ValueError("table is too large")
    reader = csv.DictReader(io.StringIO(text.strip().lstrip("\ufeff")), skipinitialspace=True)
    names = [c.rstrip("$?") for c in columns]
    header = [h.strip() for h in reader.fieldnames or []]
    missing = [n for n, c in zip(names, columns, strict=True) if n not in header]
    missing = [n for n in missing if f"{n}?" not in columns and f"{n}$?" not in columns]
    if missing:
        raise ValueError(f"table needs the columns {', '.join(names)}")
    reader.fieldnames = header
    rows: list[Row] = []
    for line, raw in enumerate(reader, 2):
        if len(rows) >= MAX_ROWS:
            raise ValueError(f"at most {MAX_ROWS} rows")
        row: Row = {}
        for name, column in zip(names, columns, strict=True):
            cell = (raw.get(name) or "").strip()
            if "$" in column:
                if not cell and "?" not in column:
                    raise ValueError(f"row {line}: {name} is empty")
                row[name] = cell
                continue
            if not cell and "?" in column:
                row[name] = math.nan
                continue
            try:
                number = float(cell)
            except ValueError as exc:
                raise ValueError(f"row {line}: {name} must be a number") from exc
            if not math.isfinite(number):
                raise ValueError(f"row {line}: {name} must be finite")
            row[name] = number
        rows.append(row)
    return rows


def parse(tool: Tool, raw: dict[str, float | str]) -> Values:
    """Validate the request against the tool's own field list."""
    unknown = set(raw) - {f.name for f in tool.fields}
    if unknown:
        raise ValueError(f"unknown inputs: {', '.join(sorted(unknown))}")
    out: Values = {}
    for f in tool.fields:
        value = raw.get(f.name, f.default)
        if f.kind in ("number", "slider"):
            try:
                number = float(value)
            except ValueError as exc:
                raise ValueError(f"{f.label} must be a number") from exc
            low, high = f.min, f.max
            if (
                not math.isfinite(number)
                or (low is not None and number < low)
                or (high is not None and number > high)
            ):
                raise ValueError(f"{f.label} must be between {low} and {high} {f.unit}".strip())
            out[f.name] = number
        elif f.kind == "csv":
            out[f.name] = parse_csv(str(value), f.columns) if str(value).strip() else []
        else:
            text = str(value)
            if f.kind == "select" and text not in f.options:
                raise ValueError(f"{f.label} must be one of {', '.join(f.options)}")
            if len(text) > 2000:
                raise ValueError(f"{f.label} is too long")
            out[f.name] = text
    return out


def num(values: Values, name: str) -> float:
    value = values[name]
    if not isinstance(value, float):
        raise TypeError(f"{name} is not a number")
    return value


def text(values: Values, name: str) -> str:
    value = values[name]
    if not isinstance(value, str):
        raise TypeError(f"{name} is not text")
    return value


def rows(values: Values, name: str) -> list[Row]:
    value = values[name]
    if not isinstance(value, list):
        raise TypeError(f"{name} is not a table")
    return value


def column(data: Sequence[Row], name: str) -> list[float]:
    return [float(r[name]) for r in data]


def groups(data: Sequence[Row], key: str, name: str) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for row in data:
        out.setdefault(str(row[key]), []).append(float(row[name]))
    return out
