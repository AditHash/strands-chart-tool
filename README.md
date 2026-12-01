# Strands Chart Tool

[![PyPI version](https://img.shields.io/pypi/v/strands-chart-tool)](https://pypi.org/project/strands-chart-tool/)
[![Python versions](https://img.shields.io/pypi/pyversions/strands-chart-tool)](https://pypi.org/project/strands-chart-tool/)
[![npm version](https://img.shields.io/npm/v/strands-chart-tool)](https://www.npmjs.com/package/strands-chart-tool)

Chart creation tools for Strands Agents, implemented natively for Python and TypeScript. Both implementations support bar, line, scatter, pie, and histogram charts from structured data or CSV, with PNG and SVG output.

## Packages

| Language | Package | Status | Source |
| --- | --- | --- | --- |
| Python | [`strands-chart-tool` on PyPI](https://pypi.org/project/strands-chart-tool/) | Published | [`python/`](python/) |
| TypeScript | [`strands-chart-tool` on npm](https://www.npmjs.com/package/strands-chart-tool) | Published | [`typescript/`](typescript/) |

The packages use the language's native Strands SDK and are released independently. Their interfaces and validation behavior are kept aligned.

## Install

```bash
pip install strands-chart-tool
```

```bash
npm install strands-chart-tool @strands-agents/sdk
```

See the [TypeScript package guide](typescript/README.md) for inputs and usage.

## Use with a Strands agent

### Python

```python
from strands import Agent
from strands_chart_tool import create_chart

agent = Agent(tools=[create_chart])
agent('Create a bar chart of sales: January 12, February 18, March 15. Save it as sales.png.')
```

### TypeScript

```typescript
import { Agent } from '@strands-agents/sdk'
import { createChart } from 'strands-chart-tool'

const agent = new Agent({ tools: [createChart] })
await agent.invoke('Create a bar chart of monthly sales and save it as sales.png.')
```

Configure a model and credentials as described in the [Strands documentation](https://strandsagents.com/docs/). The chart is saved on the filesystem of the process running the tool; the application is responsible for delivering the file to the user.

## Development

Each language package has its own instructions and toolchain:

- [Python development](python/README.md#development)
- [TypeScript development](typescript/README.md#development)

## License

Apache License 2.0. See [LICENSE](LICENSE).
