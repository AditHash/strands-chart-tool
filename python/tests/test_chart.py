import math
from unittest.mock import MagicMock

import pytest
from strands import Agent
from strands.models import Model

from strands_chart_tool import create_chart


@pytest.mark.parametrize("kind", ["bar", "line", "scatter", "pie", "histogram"])
@pytest.mark.parametrize("extension", ["png", "svg"])
def test_chart_types_create_real_images(tmp_path, kind, extension):
    path = tmp_path / f"chart.{extension}"
    result = create_chart(
        chart_type=kind,
        data=[{"x": 1, "y": 3}, {"x": 2, "y": 4}],
        x="x",
        y="y",
        output_path=str(path),
    )
    assert result["status"] == "success"
    assert result["content"][0]["json"]["row_count"] == 2
    assert result["content"][0]["json"]["format"] == extension
    contents = path.read_bytes()
    assert (
        contents.startswith(b"\x89PNG\r\n\x1a\n")
        if extension == "png"
        else b"<svg" in contents
    )


def test_strands_agent_calls_tool_and_writes_file(tmp_path):
    agent = Agent(
        model=MagicMock(spec=Model), tools=[create_chart], callback_handler=None
    )
    path = tmp_path / "agent.png"
    result = agent.tool.create_chart(
        chart_type="bar",
        data=[{"month": "Jan", "sales": 12}, {"month": "Feb", "sales": 18}],
        x="month",
        y="sales",
        output_path=str(path),
    )
    assert result["status"] == "success"
    assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_existing_output_is_not_overwritten(tmp_path):
    path = tmp_path / "existing.svg"
    path.write_text("original")
    result = create_chart(
        chart_type="pie", data=[{"x": "A", "y": 2}], x="x", y="y", output_path=str(path)
    )
    assert result["status"] == "error"
    assert path.read_text() == "original"


@pytest.mark.parametrize(
    "kind,rows,x,y",
    [
        ("pie", [{"x": "A", "y": -1}], "x", "y"),
        ("pie", [{"x": "A", "y": 0}], "x", "y"),
        ("bar", [{"x": "A", "y": 1}, {"x": "A", "y": 2}], "x", "y"),
        ("scatter", [{"x": "A", "y": 2}], "x", "y"),
        ("line", [{"x": 1, "y": math.nan}], "x", "y"),
        ("histogram", [{"x": True}], "x", ""),
        ("bar", [{"x": "A"}], "x", "y"),
    ],
)
def test_invalid_data_produces_no_file(tmp_path, kind, rows, x, y):
    path = tmp_path / "invalid.png"
    result = create_chart(chart_type=kind, data=rows, x=x, y=y, output_path=str(path))
    assert result["status"] == "error"
    assert not path.exists()


def test_horizontal_bar(tmp_path):
    result = create_chart(
        chart_type="bar",
        data=[{"x": "A", "y": -2}],
        x="x",
        y="y",
        orientation="horizontal",
        output_path=str(tmp_path / "bar.png"),
    )
    assert result["status"] == "success"


def test_strands_reports_tool_failure(tmp_path):
    agent = Agent(
        model=MagicMock(spec=Model), tools=[create_chart], callback_handler=None
    )
    result = agent.tool.create_chart(
        chart_type="pie",
        data=[{"x": "A", "y": -1}],
        x="x",
        y="y",
        output_path=str(tmp_path / "bad.png"),
    )
    assert result["status"] == "error"


def test_agent_loop_requests_chart_and_receives_tool_result(tmp_path):
    """Exercise a real Strands agent loop with a deterministic model response."""
    import json
    from copy import deepcopy

    path = tmp_path / "sales.png"
    chart_input = {
        "chart_type": "bar",
        "data": [{"month": "Jan", "sales": 12}, {"month": "Feb", "sales": 18}],
        "x": "month",
        "y": "sales",
        "output_path": str(path),
    }
    calls = []

    async def stream(messages, *args, **kwargs):
        calls.append(deepcopy(messages))
        yield {"messageStart": {"role": "assistant"}}
        if len(calls) == 1:
            yield {
                "contentBlockStart": {
                    "start": {
                        "toolUse": {"name": "create_chart", "toolUseId": "chart-1"}
                    }
                }
            }
            yield {
                "contentBlockDelta": {
                    "delta": {"toolUse": {"input": json.dumps(chart_input)}}
                }
            }
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "tool_use"}}
        else:
            yield {"contentBlockStart": {"start": {}}}
            yield {"contentBlockDelta": {"delta": {"text": "Chart created."}}}
            yield {"contentBlockStop": {}}
            yield {"messageStop": {"stopReason": "end_turn"}}
        yield {
            "metadata": {
                "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2},
                "metrics": {"latencyMs": 1},
            }
        }

    model = MagicMock(spec=Model)
    model.stream.side_effect = stream
    model.get_config.return_value = {"model_id": "test-model"}
    agent = Agent(model=model, tools=[create_chart], callback_handler=None)
    result = agent("Make a bar chart of monthly sales.")

    assert "Chart created" in str(result)
    assert len(calls) == 2
    assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    tool_results = [
        block["toolResult"]
        for message in calls[1]
        for block in message.get("content", [])
        if "toolResult" in block
    ]
    assert len(tool_results) == 1, repr(calls[1])
    assert tool_results[0]["toolUseId"] == "chart-1"
    assert tool_results[0]["status"] == "success"
    assert str(path) in json.dumps(tool_results[0])


def test_histogram_description_uses_the_plotted_field(tmp_path):
    result = create_chart(
        chart_type="histogram",
        data=[{"amount": 12}, {"amount": 18}],
        x="amount",
        y="unused_field",
        output_path=str(tmp_path / "histogram.svg"),
    )
    assert result["status"] == "success"
    assert "amount" in result["content"][0]["json"]["description"]
    assert "unused_field" not in result["content"][0]["json"]["description"]


def test_csv_input_creates_scatter_chart(tmp_path):
    path = tmp_path / "scatter.svg"
    result = create_chart(
        chart_type="scatter",
        data="spend,revenue\n1.5,10\n2.5,15\n",
        x="spend",
        y="revenue",
        output_path=str(path),
    )
    assert result["status"] == "success"
    assert result["content"][0]["json"]["row_count"] == 2
    assert b"<svg" in path.read_bytes()


@pytest.mark.parametrize(
    "data",
    [
        "x,x\na,1\n",
        "x,y\na,not-a-number\n",
        "x,y\na,1,extra\n",
        'x,y\n"unclosed,1\n',
    ],
)
def test_invalid_csv_produces_no_chart(tmp_path, data):
    path = tmp_path / "invalid.csv.png"
    result = create_chart(
        chart_type="bar", data=data, x="x", y="y", output_path=str(path)
    )
    assert result["status"] == "error"
    assert not path.exists()
