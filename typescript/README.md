# Strands Chart Tool for TypeScript

Native TypeScript chart tool for [Strands Agents](https://strandsagents.com/). It creates bar, line, scatter, pie, and histogram charts from row data or CSV and saves them as PNG or SVG without running model-generated code.

> **Release status:** The Python package is published on PyPI. The TypeScript package is implemented and tested, but has not been published to npm yet.

## Requirements

- Node.js 22 or later
- TypeScript projects using the [Strands Agents SDK](https://www.npmjs.com/package/@strands-agents/sdk)

## Install

After the first npm release:

```bash
npm install strands-chart-tool @strands-agents/sdk
```

Until then, build from this repository:

```bash
npm install
npm run build
```

## Use with a Strands agent

```typescript
import { Agent } from '@strands-agents/sdk'
import { createChart } from 'strands-chart-tool'

const agent = new Agent({ tools: [createChart] })
await agent.invoke('Create a bar chart of monthly sales and save it as sales.png.')
```

Configure a model and credentials as described in the [Strands documentation](https://strandsagents.com/docs/). The tool saves the image on the filesystem of the process running the tool; your application is responsible for delivering the file to the user.

## Call directly

```typescript
import { renderChart } from 'strands-chart-tool'

const result = await renderChart({
  chart_type: 'bar',
  data: [
    { month: 'Jan', sales: 12 },
    { month: 'Feb', sales: 18 },
  ],
  x: 'month',
  y: 'sales',
  title: 'Monthly sales',
  output_path: 'sales.png',
})
```

`renderChart` and the Strands `createChart` tool return `{ status, content }`. Successful `content[0].json` includes the absolute path, format, chart type, row count, and description. Errors return a message in `content[0].text`.

## Inputs

- `chart_type`: `bar`, `line`, `scatter`, `pie`, or `histogram`.
- `data`: 1–10,000 row objects or CSV text with a header. CSV input is capped at 2 million characters. Numeric fields needed by the selected chart are parsed from CSV.
- `x` and `y`: field names. `y` is omitted for histograms. Scatter and histogram x values and all y values must be finite numbers.
- Bar and pie category labels must be unique and limited to 50. Pie values must be nonnegative with a positive total.
- `title`, `x_label`, and `y_label`: optional labels.
- `orientation`: `vertical` by default; `horizontal` is available for bar charts.
- `bins`: histogram bin count from 1 to 100; default is 10.
- `output_path`: `.png` or `.svg` path in an existing directory. Existing files are never overwritten.

Data is plotted in input order. Aggregate and sort data before calling the tool when needed. The tool accepts in-memory rows or CSV text; your application loads files and passes their contents.

## Development

```bash
npm ci
npm test
npm run typecheck
npm run build
```

Tests render every chart type in both formats and exercise the tool inside a Strands agent loop with a deterministic local model, so no cloud credentials are needed.

## Release

TypeScript releases use `typescript-vX.Y.Z` Git tags and GitHub Actions trusted publishing to npm. Configure `AditHash/strands-chart-tool`, workflow `publish-typescript.yml`, environment `npm` as the package's trusted publisher on npmjs.com. The workflow is ready but publishing waits for the first npm release setup.

## License

Apache License 2.0. See [LICENSE](LICENSE).
