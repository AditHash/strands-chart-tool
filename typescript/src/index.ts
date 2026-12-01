import { open } from "node:fs/promises";
import path from "node:path";
import { parse } from "csv-parse/sync";
import sharp from "sharp";
import { parse as parseVega, View } from "vega";
import { compile } from "vega-lite";
import { tool } from "@strands-agents/sdk";
import { z } from "zod";

export const chartTypes = [
  "bar",
  "line",
  "scatter",
  "pie",
  "histogram",
] as const;
export type ChartType = (typeof chartTypes)[number];
export type ChartRow = Record<string, string | number | boolean | null>;

export interface CreateChartOptions {
  chart_type: ChartType;
  data: ChartRow[] | string;
  x: string;
  y?: string;
  title?: string;
  output_path?: string;
  x_label?: string;
  y_label?: string;
  orientation?: "vertical" | "horizontal";
  bins?: number;
}

export interface ChartSuccess {
  status: "success";
  content: [
    {
      json: {
        path: string;
        format: "png" | "svg";
        chart_type: ChartType;
        row_count: number;
        description: string;
      };
    },
  ];
}

export interface ChartError {
  status: "error";
  content: [{ text: string }];
}

export type ChartResult = ChartSuccess | ChartError;

const MAX_ROWS = 10_000;
const MAX_CATEGORIES = 50;
const MAX_CSV_CHARS = 2_000_000;

function fail(message: string): never {
  throw new Error(message);
}

function parseCsv(raw: string, options: CreateChartOptions): ChartRow[] {
  if (raw.length > MAX_CSV_CHARS)
    fail("CSV input exceeds 2 million characters");
  let records: string[][];
  try {
    records = parse(raw, {
      bom: true,
      skip_empty_lines: true,
      relax_column_count: false,
      max_record_size: MAX_CSV_CHARS,
      cast: false,
    }) as string[][];
  } catch (error) {
    fail(
      `Invalid CSV: ${error instanceof Error ? error.message : String(error)}`,
    );
  }
  const header = records[0];
  if (!header?.length || header.some((field) => !field.trim()))
    fail("CSV must have a nonempty header row");
  if (new Set(header).size !== header.length)
    fail("CSV field names must be unique");
  if (records.length < 2)
    fail(`data must contain 1 to ${MAX_ROWS} row objects`);
  if (records.length - 1 > MAX_ROWS)
    fail(`CSV may contain at most ${MAX_ROWS} rows`);
  const numericFields = new Set<string>();
  if (options.chart_type === "scatter" || options.chart_type === "histogram")
    numericFields.add(options.x);
  if (options.chart_type !== "histogram") numericFields.add(options.y ?? "");
  return records.slice(1).map((cells, rowIndex) => {
    if (cells.length !== header.length)
      fail(`CSV row ${rowIndex + 2} has the wrong number of fields`);
    return Object.fromEntries(
      header.map((field, index) => {
        const cell = cells[index] ?? "";
        if (!numericFields.has(field)) return [field, cell];
        const number = Number(cell);
        if (!cell.trim() || !Number.isFinite(number))
          fail(`CSV field ${JSON.stringify(field)} must contain numbers`);
        return [field, number];
      }),
    ) as ChartRow;
  });
}

function numericValues(rows: ChartRow[], field: string): number[] {
  if (!field) fail("A field name is required");
  return rows.map((row, index) => {
    if (!(field in row))
      fail(`Row ${index + 1} is missing field ${JSON.stringify(field)}`);
    const value = row[field];
    if (typeof value !== "number" || !Number.isFinite(value))
      fail(`Field ${JSON.stringify(field)} must contain finite numbers`);
    return value;
  });
}

function validate(options: CreateChartOptions): {
  rows: ChartRow[];
  output: string;
  format: "png" | "svg";
} {
  if (!chartTypes.includes(options.chart_type))
    fail("chart_type must be bar, line, scatter, pie, or histogram");
  if (typeof options.x !== "string" || !options.x)
    fail("A field name is required");
  const rows =
    typeof options.data === "string"
      ? parseCsv(options.data, options)
      : options.data;
  if (
    !Array.isArray(rows) ||
    rows.length < 1 ||
    rows.length > MAX_ROWS ||
    rows.some((row) => !row || typeof row !== "object" || Array.isArray(row))
  ) {
    fail(`data must contain 1 to ${MAX_ROWS} row objects`);
  }
  const x = options.x;
  if (!x) fail("A field name is required");
  const xs = rows.map((row, index) => {
    if (!(x in row))
      fail(`Row ${index + 1} is missing field ${JSON.stringify(x)}`);
    return row[x];
  });
  const ys =
    options.chart_type === "histogram"
      ? []
      : numericValues(rows, options.y ?? "");
  if (options.chart_type === "scatter" || options.chart_type === "histogram")
    numericValues(rows, x);
  else {
    for (const value of xs) {
      if (
        typeof value === "boolean" ||
        value === null ||
        (typeof value !== "string" && typeof value !== "number") ||
        (typeof value === "string" && (!value.trim() || value.length > 200)) ||
        (typeof value === "number" && !Number.isFinite(value))
      ) {
        fail(
          `Field ${JSON.stringify(x)} must contain nonempty strings or finite numbers`,
        );
      }
    }
    if (options.chart_type === "bar" || options.chart_type === "pie") {
      const labels = xs.map(String);
      if (labels.length > MAX_CATEGORIES)
        fail(
          `${options.chart_type} charts support at most ${MAX_CATEGORIES} categories`,
        );
      if (new Set(labels).size !== labels.length)
        fail(
          `${options.chart_type} category labels must be unique; aggregate duplicate categories first`,
        );
    }
  }
  if (ys.some((value) => value < 0) && options.chart_type === "pie")
    fail("Pie values must be nonnegative and have a positive total");
  if (options.chart_type === "pie" && !ys.some((value) => value > 0))
    fail("Pie values must be nonnegative and have a positive total");
  if (
    options.chart_type === "line" &&
    new Set(xs.map((value) => typeof value === "string")).size > 1
  )
    fail("Line chart x values must be all strings or all numbers");
  if (
    !["vertical", "horizontal"].includes(options.orientation ?? "vertical") ||
    (options.orientation === "horizontal" && options.chart_type !== "bar")
  ) {
    fail(
      "orientation must be vertical; horizontal is available for bar charts only",
    );
  }
  if (
    !Number.isInteger(options.bins ?? 10) ||
    (options.bins ?? 10) < 1 ||
    (options.bins ?? 10) > 100
  )
    fail("bins must be an integer between 1 and 100");
  const output = options.output_path ?? "chart.png";
  if (!output) fail("output_path must be a nonempty path");
  const extension = path.extname(output).toLowerCase();
  if (extension !== ".png" && extension !== ".svg")
    fail("output_path must end in .png or .svg");
  return { rows, output, format: extension.slice(1) as "png" | "svg" };
}

function makeSpec(options: CreateChartOptions, rows: ChartRow[]) {
  const x = options.x;
  const y = options.y ?? "";
  const horizontal = options.orientation === "horizontal";
  const category = {
    field: x,
    type: "nominal" as const,
    title: options.x_label || x,
    sort: null,
  };
  const quantitativeX = {
    field: x,
    type: "quantitative" as const,
    title: options.x_label || x,
  };
  const quantitativeY = {
    field: y,
    type: "quantitative" as const,
    title: options.y_label || y,
    scale: options.chart_type === "bar" ? { zero: true } : undefined,
  };
  let mark: object;
  let encoding: Record<string, unknown>;
  if (options.chart_type === "bar") {
    mark = { type: "bar", tooltip: true };
    encoding = horizontal
      ? { y: category, x: quantitativeY }
      : { x: category, y: quantitativeY };
  } else if (options.chart_type === "line") {
    mark = { type: "line", point: rows.length <= 100, tooltip: true };
    encoding = {
      x: {
        field: x,
        type: typeof rows[0]?.[x] === "string" ? "ordinal" : "quantitative",
        title: options.x_label || x,
        sort: null,
      },
      y: quantitativeY,
    };
  } else if (options.chart_type === "scatter") {
    mark = { type: "point", tooltip: true };
    encoding = { x: quantitativeX, y: quantitativeY };
  } else if (options.chart_type === "pie") {
    mark = { type: "arc", tooltip: true, outerRadius: 150 };
    encoding = {
      theta: { field: y, type: "quantitative" },
      color: { field: x, type: "nominal", title: options.x_label || x },
      tooltip: [{ field: x }, { field: y, type: "quantitative" }],
    };
  } else {
    mark = { type: "bar", tooltip: true };
    encoding = {
      x: {
        bin: { maxbins: options.bins ?? 10 },
        field: x,
        type: "quantitative",
        title: options.x_label || x,
      },
      y: {
        aggregate: "count",
        type: "quantitative",
        title: options.y_label || "Frequency",
      },
    };
  }
  return {
    $schema: "https://vega.github.io/schema/vega-lite/v6.json",
    width: 720,
    height: 400,
    title: options.title || undefined,
    data: { values: rows },
    mark,
    encoding,
    config: {
      view: { stroke: null },
      axis: { labelFontSize: 12, titleFontSize: 14 },
    },
  };
}

export async function renderChart(
  options: CreateChartOptions,
): Promise<ChartResult> {
  try {
    const { rows, output, format } = validate(options);
    const spec = makeSpec(options, rows);
    const runtimeSpec = compile(spec as never).spec;
    const view = new View(parseVega(runtimeSpec), { renderer: "none" });
    let svg: string;
    try {
      svg = await view.toSVG();
    } finally {
      view.finalize();
    }
    const bytes =
      format === "svg"
        ? Buffer.from(svg)
        : await sharp(Buffer.from(svg)).png().toBuffer();
    const handle = await open(output, "wx");
    try {
      await handle.writeFile(bytes);
    } catch (error) {
      await handle.close();
      await import("node:fs/promises").then(({ unlink }) =>
        unlink(output).catch(() => undefined),
      );
      throw error;
    }
    await handle.close();
    const description = `${options.chart_type} chart of ${options.chart_type === "histogram" ? xField(options) : options.y} from ${rows.length} rows`;
    return {
      status: "success",
      content: [
        {
          json: {
            path: path.resolve(output),
            format,
            chart_type: options.chart_type,
            row_count: rows.length,
            description,
          },
        },
      ],
    };
  } catch (error) {
    return {
      status: "error",
      content: [
        { text: error instanceof Error ? error.message : String(error) },
      ],
    };
  }
}

function xField(options: CreateChartOptions): string {
  return options.x;
}

const inputSchema = z.object({
  chart_type: z
    .enum(chartTypes)
    .describe("Chart type: bar, line, scatter, pie, or histogram."),
  data: z
    .union([
      z.array(
        z
          .object({})
          .catchall(z.union([z.string(), z.number(), z.boolean(), z.null()])),
      ),
      z.string(),
    ])
    .describe("Rows as objects or CSV text with a header."),
  x: z
    .string()
    .describe(
      "Category or horizontal field; numeric for scatter and histogram.",
    ),
  y: z
    .string()
    .optional()
    .describe("Numeric value field; not needed for histogram."),
  title: z.string().optional(),
  output_path: z
    .string()
    .optional()
    .describe("PNG or SVG output path. Existing files are never overwritten."),
  x_label: z.string().optional(),
  y_label: z.string().optional(),
  orientation: z.enum(["vertical", "horizontal"]).optional(),
  bins: z.number().int().min(1).max(100).optional(),
});

/** Strands Agents tool for rendering data as PNG or SVG charts. */
export const createChart = tool({
  name: "create_chart",
  description:
    "Create bar, line, scatter, pie, or histogram visualizations from structured rows or CSV. Saves a PNG or SVG file without executing generated code.",
  inputSchema,
  callback: (input) => renderChart(input),
});
