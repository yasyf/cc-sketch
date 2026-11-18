from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from cc_sketch import page, svg
from cc_sketch.render import SVG, headless

ORDERS = json.loads((Path(__file__).parent.parent / "examples" / "orders.json").read_text())
GOLDEN = Path(__file__).parent / "golden" / "orders.svg"
NUMBER = re.compile(r"-?\d+\.\d+")
STROKE = re.compile(r' d="[^"]*"')

pytestmark = pytest.mark.anyio


def rounded(drawn: str) -> str:
    laid = STROKE.sub("", NUMBER.sub(lambda found: str(round(float(found[0]))), drawn))
    return laid.replace("><", ">\n<") + "\n"


async def test_the_same_board_lands_on_the_same_coordinates() -> None:
    first, second = await svg(ORDERS), await svg(ORDERS)
    assert first == second


async def test_a_still_drawing_does_not_depend_on_the_window_height(tmp_path: Path) -> None:
    drawn = tmp_path / "board.html"
    drawn.write_text(page(ORDERS, width=1200))
    short, tall = [
        max(SVG.findall(await headless(drawn, tmp_path, f"--window-size=1200,{height}", "--dump-dom")), key=len)
        for height in (300, 1600)
    ]
    assert short == tall


async def test_every_box_label_and_arrow_lands_where_its_golden_says() -> None:
    drawn = rounded(await svg(ORDERS))
    if os.environ.get("UPDATE_GOLDEN"):
        GOLDEN.write_text(drawn)
    if drawn != GOLDEN.read_text():
        GOLDEN.with_suffix(".actual.svg").write_text(drawn)
    assert drawn == GOLDEN.read_text()
