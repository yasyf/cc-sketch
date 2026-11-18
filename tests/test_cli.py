from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner

from cc_sketch.cli import main

ORDERS = Path(__file__).parent.parent / "examples" / "orders.json"


def test_check_passes_a_good_board() -> None:
    result = CliRunner().invoke(main, ["check", str(ORDERS)])
    assert (result.exit_code, result.output) == (0, "")


def test_check_lists_problems_and_fails(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"title": "x", "blocks": []}))
    result = CliRunner().invoke(main, ["check", str(bad)])
    assert (result.exit_code, result.output) == (1, "board.blocks has 0 items; it takes 2 to 10\n")


def test_render_writes_a_self_contained_page(tmp_path: Path) -> None:
    out = tmp_path / "board.html"
    result = CliRunner().invoke(main, ["render", str(ORDERS), "--html", str(out)])
    assert result.exit_code == 0
    page = out.read_text()
    assert "<title>An order is on disk before the shopper hears yes</title>" in page
    assert "fonts.googleapis.com" not in page and 'src="http' not in page


def test_render_needs_an_output() -> None:
    result = CliRunner().invoke(main, ["render", str(ORDERS)])
    assert result.exit_code == 2
    assert "give --html, --png or both" in result.output
