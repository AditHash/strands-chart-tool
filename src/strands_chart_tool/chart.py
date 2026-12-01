"""Render bounded, structured data as a chart without executing generated code."""
from pathlib import Path
from math import isfinite
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from strands import tool


@tool
def create_chart(chart_type: str, data: list[dict], x: str, y: str = "", title: str = "", output_path: str = "chart.png") -> dict:
    """Create a bar, line, scatter, pie or histogram chart from rows of data.

    Args:
        chart_type: One of bar, line, scatter, pie, histogram.
        data: List of row objects. Maximum 10000 rows.
        x: Category, horizontal axis, or histogram numeric field.
        y: Numeric field for all chart types except histogram.
        title: Optional chart title.
        output_path: Output file path ending in .png or .svg. Existing files are not overwritten.

    Returns:
        Chart file path and a description, or a validation error.
    """
    try:
        if chart_type not in {"bar", "line", "scatter", "pie", "histogram"}:
            raise ValueError("Unsupported chart type")
        if not isinstance(data, list) or not 1 <= len(data) <= 10000 or not all(isinstance(row, dict) for row in data):
            raise ValueError("data must contain 1 to 10000 row objects")
        if not x or (chart_type != "histogram" and not y):
            raise ValueError("x and the required y field must be provided")
        if any(x not in row or (chart_type != "histogram" and y not in row) for row in data):
            raise ValueError("Every row must contain the requested fields")
        xs = [row[x] for row in data]
        ys = [row[y] for row in data] if chart_type != "histogram" else []
        def numeric(values):
            return all(isinstance(v, (int, float)) and not isinstance(v, bool) and isfinite(v) for v in values)
        if chart_type == "histogram" and not numeric(xs):
            raise ValueError("Histogram values must be finite numbers")
        if chart_type != "histogram" and not numeric(ys):
            raise ValueError("y values must be finite numbers")
        if chart_type == "scatter" and not numeric(xs):
            raise ValueError("Scatter x values must be finite numbers")
        if chart_type in {"bar", "pie", "line"} and not all(isinstance(v, (str, int, float)) and not isinstance(v, bool) for v in xs):
            raise ValueError("x values must be strings or numbers")
        if chart_type == "pie" and (any(v < 0 for v in ys) or sum(ys) <= 0):
            raise ValueError("Pie values must be nonnegative with a positive total")
        path = Path(output_path)
        if path.suffix.lower() not in {".png", ".svg"}:
            raise ValueError("output_path must end in .png or .svg")
        fig, ax = plt.subplots(figsize=(8, 5), layout="constrained")
        try:
            if chart_type == "bar":
                ax.bar([str(v) for v in xs], ys)
                ax.set_ylim(min(0, ax.get_ylim()[0]), max(0, ax.get_ylim()[1]))
            elif chart_type == "line":
                ax.plot(xs, ys, marker="o")
            elif chart_type == "scatter":
                ax.scatter(xs, ys)
            elif chart_type == "pie":
                ax.pie(ys, labels=[str(v) for v in xs])
            else:
                ax.hist(xs, bins="auto")
            ax.set_title(title)
            if chart_type != "pie":
                ax.set_xlabel(x)
                ax.set_ylabel("Frequency" if chart_type == "histogram" else y)
            with path.open("xb") as output:
                try:
                    fig.savefig(output, format=path.suffix[1:].lower(), dpi=150)
                except Exception:
                    path.unlink(missing_ok=True)
                    raise
        finally:
            plt.close(fig)
        return {"status": "success", "path": str(path.resolve()), "description": f"{chart_type} chart with {len(data)} rows"}
    except (ValueError, OSError, TypeError) as exc:
        return {"status": "error", "error": str(exc)}
