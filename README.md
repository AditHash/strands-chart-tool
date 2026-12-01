# Strands Chart Tool

A Python tool for creating charts from structured data in [Strands Agents](https://strandsagents.com/). It produces PNG and SVG files without executing model-generated plotting code.

## Install

Install from GitHub:

```bash
pip install git+https://github.com/AditHash/strands-chart-tool.git
```

After the first PyPI release, install with `pip install strands-chart-tool`.

## Use with a Strands agent

```python
from strands import Agent
from strands_chart_tool import create_chart

agent = Agent(tools=[create_chart])
agent('Create a bar chart of sales: January 12, February 18, March 15. Save it as sales.png.')
```

Configure a model and credentials as described in the Strands documentation. The chart is saved on the filesystem of the process running the tool; the application is responsible for delivering the file to the user.

The tool can also be called directly:

```python
result = create_chart(
    chart_type="bar",
    data=[{"month": "Jan", "sales": 12}, {"month": "Feb", "sales": 18}],
    x="month",
    y="sales",
    title="Monthly sales",
    output_path="sales.png",
)
print(result)
```

## Inputs

- `chart_type`: `bar`, `line`, `scatter`, `pie`, or `histogram`.
- `data`: 1–10,000 row objects, or CSV text with a unique header row and no more than 2 million characters. Numeric fields required by the chart are parsed from CSV; category and line x values remain strings. Values are plotted in input order; aggregate and sort data beforehand as needed. The tool does not read input files; load CSV text in your application and pass it in.
- `x` and `y`: field names. `y` is unnecessary for a histogram. Scatter and histogram x values and all y values must be finite numbers. Bar and pie labels must be unique, with at most 50 categories. Pie values must be nonnegative with a positive total.
- `title`, `x_label`, and `y_label`: optional text. Labels follow the data fields: for horizontal bars, `x_label` labels the category axis and `y_label` labels the value axis.
- `orientation`: `vertical` (default), or `horizontal` for bar charts.
- `bins`: histogram bin count, from 1 to 100 (default 10).
- `output_path`: a `.png` or `.svg` path in an existing directory. Existing files are never overwritten.

The return value uses the Strands tool-result format: `status` and a `content` list. On success, `content[0]["json"]` contains the absolute `path`, format, chart type, and row count; on failure, `content[0]["text"]` contains an error message. Output paths are controlled by the caller and run with the process's filesystem permissions.

## Development

```bash
pip install -e '.[test]'
python -m pytest
```

## License

Apache License 2.0. See [LICENSE](LICENSE).
