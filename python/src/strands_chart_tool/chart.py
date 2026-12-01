"""Create charts from structured data without executing generated code."""

from __future__ import annotations

import csv
import io
import math
from pathlib import Path
from typing import Any, Literal

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from strands import tool

ChartType = Literal["bar", "line", "scatter", "pie", "histogram"]
MAX_ROWS = 10_000
MAX_CATEGORIES = 50


def _values(data: list[dict[str, Any]], field: str) -> list[Any]:
    if not field:
        raise ValueError("A field name is required")
    for index, row in enumerate(data):
        if field not in row:
            raise ValueError(f"Row {index + 1} is missing field {field!r}")
    return [row[field] for row in data]


def _numbers(values: list[Any], field: str) -> None:
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"Field {field!r} must contain finite numbers")
        try:
            finite = math.isfinite(value)
        except OverflowError:
            finite = False
        if not finite:
            raise ValueError(f"Field {field!r} must contain finite numbers")


def _parse_csv(raw: str, chart_type: str, x: str, y: str) -> list[dict[str, Any]]:
    """Parse CSV text; only fields that must be numeric are converted."""
    if len(raw) > 2_000_000:
        raise ValueError("CSV input exceeds 2 million characters")
    try:
        reader = csv.reader(io.StringIO(raw, newline=""), strict=True)
        header = next(reader, None)
        if not header or any(not name.strip() for name in header):
            raise ValueError("CSV must have a nonempty header row")
        if len(set(header)) != len(header):
            raise ValueError("CSV field names must be unique")
        numeric_fields = {x} if chart_type in {"scatter", "histogram"} else set()
        if chart_type != "histogram":
            numeric_fields.add(y)
        rows: list[dict[str, Any]] = []
        for line in reader:
            if not line:
                continue
            if len(line) != len(header):
                raise ValueError(
                    f"CSV row ending at line {reader.line_num} has the wrong number of fields"
                )
            if len(rows) >= MAX_ROWS:
                raise ValueError(f"CSV may contain at most {MAX_ROWS} rows")
            row: dict[str, Any] = dict(zip(header, line))
            for field in numeric_fields:
                if field in row:
                    try:
                        row[field] = float(row[field])
                    except ValueError as exc:
                        raise ValueError(
                            f"CSV field {field!r} must contain numbers"
                        ) from exc
            rows.append(row)
        return rows
    except csv.Error as exc:
        raise ValueError(f"Invalid CSV: {exc}") from exc


def _validate(
    chart_type: str,
    data: list[dict[str, Any]],
    x: str,
    y: str,
    output_path: str,
    orientation: str,
    bins: int,
) -> tuple[list[Any], list[Any], Path]:
    if chart_type not in {"bar", "line", "scatter", "pie", "histogram"}:
        raise ValueError("chart_type must be bar, line, scatter, pie, or histogram")
    if (
        not isinstance(data, list)
        or not 1 <= len(data) <= MAX_ROWS
        or not all(isinstance(row, dict) for row in data)
    ):
        raise ValueError(f"data must contain 1 to {MAX_ROWS} row objects")
    if orientation not in {"vertical", "horizontal"} or (
        orientation == "horizontal" and chart_type != "bar"
    ):
        raise ValueError(
            "orientation must be vertical; horizontal is available for bar charts only"
        )
    if isinstance(bins, bool) or not isinstance(bins, int) or not 1 <= bins <= 100:
        raise ValueError("bins must be an integer between 1 and 100")
    xs = _values(data, x)
    ys = _values(data, y) if chart_type != "histogram" else []
    if chart_type in {"histogram", "scatter"}:
        _numbers(xs, x)
    else:
        for value in xs:
            if (
                isinstance(value, bool)
                or not isinstance(value, (str, int, float))
                or (isinstance(value, str) and (not value.strip() or len(value) > 200))
            ):
                raise ValueError(
                    f"Field {x!r} must contain nonempty strings or finite numbers"
                )
            if isinstance(value, (int, float)):
                _numbers([value], x)
        if chart_type in {"bar", "pie"}:
            labels = [str(value) for value in xs]
            if len(labels) > MAX_CATEGORIES:
                raise ValueError(
                    f"{chart_type} charts support at most {MAX_CATEGORIES} categories"
                )
            if len(set(labels)) != len(labels):
                raise ValueError(
                    f"{chart_type} category labels must be unique; aggregate duplicate categories first"
                )
    if ys:
        _numbers(ys, y)
    if chart_type == "line" and len({type(v) is str for v in xs}) > 1:
        raise ValueError("Line chart x values must be all strings or all numbers")
    if chart_type == "pie" and (any(v < 0 for v in ys) or not any(v > 0 for v in ys)):
        raise ValueError("Pie values must be nonnegative and have a positive total")
    if not isinstance(output_path, str) or not output_path:
        raise ValueError("output_path must be a nonempty path")
    path = Path(output_path)
    if path.suffix.lower() not in {".png", ".svg"}:
        raise ValueError("output_path must end in .png or .svg")
    return xs, ys, path


@tool
def create_chart(
    chart_type: ChartType,
    data: list[dict[str, Any]] | str,
    x: str,
    y: str = "",
    title: str = "",
    output_path: str = "chart.png",
    x_label: str = "",
    y_label: str = "",
    orientation: Literal["vertical", "horizontal"] = "vertical",
    bins: int = 10,
) -> dict[str, Any]:
    """Create a chart from structured rows, saving a PNG or SVG file.

    Args:
        chart_type: One of bar, line, scatter, pie, histogram.
        data: Row objects or CSV text with a header; up to 10000 rows.
        x: Category or horizontal field; numeric values for scatter and histogram.
        y: Numeric value field, required except for histogram.
        title: Optional chart title.
        output_path: PNG or SVG path. Existing files are never overwritten.
        x_label: Label for the x data field, defaulting to x.
        y_label: Label for the y data field, or Frequency for histograms.
        orientation: Bar direction; horizontal is only supported for bars.
        bins: Number of histogram bins, between 1 and 100.

    Returns:
        A result with file path and chart metadata, or an error message.
    """
    try:
        if isinstance(data, str):
            data = _parse_csv(data, chart_type, x, y)
        xs, ys, path = _validate(chart_type, data, x, y, output_path, orientation, bins)
        fig = Figure(figsize=(9, 5.5), layout="constrained")
        FigureCanvasAgg(fig)
        ax = fig.subplots()
        if chart_type == "bar":
            labels = [str(v) for v in xs]
            if orientation == "horizontal":
                ax.barh(labels, ys)
                ax.set_xlabel(y_label or y)
                ax.set_ylabel(x_label or x)
                low, high = ax.get_xlim()
                ax.set_xlim(min(0, low), max(0, high))
            else:
                ax.bar(labels, ys)
                low, high = ax.get_ylim()
                ax.set_ylim(min(0, low), max(0, high))
        elif chart_type == "line":
            ax.plot(xs, ys, marker="o" if len(xs) <= 100 else None)
        elif chart_type == "scatter":
            ax.scatter(xs, ys)
        elif chart_type == "pie":
            ax.pie(ys, labels=[str(v) for v in xs])
        else:
            ax.hist(xs, bins=bins)
        ax.set_title(title)
        if chart_type != "pie" and not (
            chart_type == "bar" and orientation == "horizontal"
        ):
            ax.set_xlabel(x_label or x)
            ax.set_ylabel(y_label or ("Frequency" if chart_type == "histogram" else y))
        if (
            chart_type != "pie"
            and orientation != "horizontal"
            and len(xs) > 5
            and isinstance(xs[0], str)
        ):
            ax.tick_params(axis="x", labelrotation=45)
        with path.open("xb") as output:
            try:
                fig.savefig(output, format=path.suffix[1:].lower(), dpi=150)
            except Exception:
                path.unlink(missing_ok=True)
                raise
        return {
            "status": "success",
            "content": [
                {
                    "json": {
                        "path": str(path.resolve()),
                        "format": path.suffix[1:].lower(),
                        "chart_type": chart_type,
                        "row_count": len(data),
                        "description": f"{chart_type} chart of {x if chart_type == 'histogram' else y} from {len(data)} rows",
                    }
                }
            ],
        }
    except (ValueError, OSError, TypeError, OverflowError) as exc:
        return {"status": "error", "content": [{"text": str(exc)}]}
