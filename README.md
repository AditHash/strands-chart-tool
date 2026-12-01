# Strands Chart Tool

Create bar, line, scatter, pie, and histogram charts from structured data in a Strands agent. Charts export to PNG or SVG; no model-generated plotting code is executed.

## Install

```bash
pip install .
```

## Use with Strands

```python
from strands import Agent
from strands_chart_tool import create_chart

agent = Agent(tools=[create_chart])
agent('Create a bar chart of sales: January 12, February 18, March 15. Save it as sales.png.')
```

The tool accepts a list of row objects, a chart type, `x` and (except for histograms) `y` field names, an optional title, and an output path. Histogram `x` values and all `y` values must be finite numbers; scatter `x` must also be numeric. Pie values must be nonnegative and have a positive total. Output paths must end in `.png` or `.svg` and must not already exist. Parent directories must already exist. Files are written by the process running the agent, so configure its filesystem access appropriately.

```bash
pip install '.[test]'
pytest
```
