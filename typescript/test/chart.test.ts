import { mkdtemp, readFile, rm, stat, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import sharp from "sharp";
import {
  Agent,
  Model,
  ModelContentBlockStartEvent,
  ModelMessageStartEvent,
  ModelMessageStopEvent,
  ModelContentBlockDeltaEvent,
  ModelContentBlockStopEvent,
  type BaseModelConfig,
  type ModelStreamEvent,
  type StreamOptions,
} from "@strands-agents/sdk";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { createChart, renderChart, type ChartType } from "../src/index.js";

const rows = [
  { label: "Alpha", x: 1, y: 10 },
  { label: "Beta", x: 2, y: 20 },
  { label: "Gamma", x: 3, y: 15 },
];

let directory: string;
beforeEach(async () => {
  directory = await mkdtemp(path.join(os.tmpdir(), "strands-chart-"));
});
afterEach(async () => {
  await rm(directory, { recursive: true, force: true });
});

describe("renderChart", () => {
  it.each<ChartType>(["bar", "line", "scatter", "pie", "histogram"])(
    "renders %s chart as PNG and SVG",
    async (chart_type) => {
      for (const extension of ["png", "svg"] as const) {
        const output_path = path.join(directory, `${chart_type}.${extension}`);
        const result = await renderChart({
          chart_type,
          data: rows,
          x: chart_type === "bar" || chart_type === "pie" ? "label" : "x",
          y: chart_type === "histogram" ? undefined : "y",
          output_path,
          title: `${chart_type} test`,
        });
        expect(result.status).toBe("success");
        expect((await stat(output_path)).size).toBeGreaterThan(100);
        if (extension === "png") {
          const metadata = await sharp(output_path).metadata();
          expect(metadata.format).toBe("png");
          expect(metadata.width).toBeGreaterThan(100);
        } else {
          expect(await readFile(output_path, "utf8")).toContain("<svg");
        }
      }
    },
  );

  it("parses CSV and converts chart-required numeric fields", async () => {
    const output_path = path.join(directory, "from-csv.svg");
    const result = await renderChart({
      chart_type: "bar",
      data: "month,revenue\nJan,12\nFeb,18\n",
      x: "month",
      y: "revenue",
      output_path,
    });
    expect(result.status).toBe("success");
    expect(await readFile(output_path, "utf8")).toContain("<svg");
  });

  it("rejects invalid fields and preserves existing files", async () => {
    const invalid = await renderChart({
      chart_type: "scatter",
      data: rows,
      x: "missing",
      y: "y",
      output_path: path.join(directory, "bad.png"),
    });
    expect(invalid.status).toBe("error");
    expect(invalid.content[0]).toHaveProperty("text");

    const output_path = path.join(directory, "preserve.svg");
    await writeFile(output_path, "keep me");
    const result = await renderChart({
      chart_type: "bar",
      data: rows,
      x: "label",
      y: "y",
      output_path,
    });
    expect(result.status).toBe("error");
    expect(await readFile(output_path, "utf8")).toBe("keep me");
  });
});

describe("Strands SDK tool", () => {
  it("executes through the SDK tool wrapper and returns tool result metadata", async () => {
    const output_path = path.join(directory, "agent-tool.png");
    const result = await createChart.invoke({
      chart_type: "bar",
      data: rows,
      x: "label",
      y: "y",
      output_path,
    });
    expect(result.status).toBe("success");
    expect((await sharp(output_path).metadata()).format).toBe("png");
  });

  it("runs through an Agent tool-call loop without external model credentials", async () => {
    class ScriptedModel extends Model {
      private config: BaseModelConfig = { modelId: "local-test-model" };
      private calls = 0;

      updateConfig(config: BaseModelConfig): void {
        this.config = { ...this.config, ...config };
      }
      getConfig(): BaseModelConfig {
        return this.config;
      }

      async *stream(
        _messages: never[],
        _options?: StreamOptions,
      ): AsyncIterable<ModelStreamEvent> {
        this.calls += 1;
        yield new ModelMessageStartEvent({
          type: "modelMessageStartEvent",
          role: "assistant",
        });
        if (this.calls === 1) {
          const input = JSON.stringify({
            chart_type: "bar",
            data: rows,
            x: "label",
            y: "y",
            output_path: path.join(directory, "agent-loop.svg"),
          });
          yield new ModelContentBlockStartEvent({
            type: "modelContentBlockStartEvent",
            start: {
              type: "toolUseStart",
              name: "create_chart",
              toolUseId: "chart-1",
            },
          });
          yield new ModelContentBlockDeltaEvent({
            type: "modelContentBlockDeltaEvent",
            delta: { type: "toolUseInputDelta", input },
          });
          yield new ModelContentBlockStopEvent({
            type: "modelContentBlockStopEvent",
          });
          yield new ModelMessageStopEvent({
            type: "modelMessageStopEvent",
            stopReason: "toolUse",
          });
        } else {
          yield new ModelContentBlockDeltaEvent({
            type: "modelContentBlockDeltaEvent",
            delta: { type: "textDelta", text: "Chart saved." },
          });
          yield new ModelMessageStopEvent({
            type: "modelMessageStopEvent",
            stopReason: "endTurn",
          });
        }
      }
    }

    const agent = new Agent({
      model: new ScriptedModel(),
      tools: [createChart],
    });
    const result = await agent.invoke(
      "Create bar chart of category and values.",
    );
    expect(result.stopReason).toBe("endTurn");
    expect(
      await readFile(path.join(directory, "agent-loop.svg"), "utf8"),
    ).toContain("<svg");
  });
});
