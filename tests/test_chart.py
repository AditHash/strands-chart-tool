from strands_chart_tool import create_chart


def test_chart_types(tmp_path):
    rows = [{"x": 1, "y": 3}, {"x": 2, "y": 4}]
    for kind in ("bar", "line", "scatter", "pie", "histogram"):
        path = tmp_path / f"{kind}.png"
        result = create_chart(chart_type=kind, data=rows, x="x", y="y", output_path=str(path))
        assert result["status"] == "success"
        assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_invalid_and_existing_output(tmp_path):
    path = tmp_path / "chart.svg"
    rows = [{"label": "A", "value": 2}]
    assert create_chart(chart_type="pie", data=rows, x="label", y="value", output_path=str(path))["status"] == "success"
    original = path.read_bytes()
    assert create_chart(chart_type="pie", data=rows, x="label", y="value", output_path=str(path))["status"] == "error"
    assert path.read_bytes() == original
    assert create_chart(chart_type="pie", data=[{"label": "A", "value": -1}], x="label", y="value", output_path=str(tmp_path / "bad.png"))["status"] == "error"
