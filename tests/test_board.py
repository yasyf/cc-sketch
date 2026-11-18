from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from cc_sketch import BoardError, check, problems

ORDERS = json.loads((Path(__file__).parent.parent / "examples" / "orders.json").read_text())


def changed(**edits: Any) -> dict[str, Any]:
    board = copy.deepcopy(ORDERS)
    board.update(edits)
    return board


def test_the_example_board_draws() -> None:
    assert problems(ORDERS) == []


def test_a_board_without_a_title_says_so_and_nothing_else() -> None:
    board = changed()
    del board["title"]
    assert problems(board) == ["board needs title"]


def test_more_than_ten_blocks_is_refused_with_the_limit() -> None:
    block = ORDERS["blocks"][-1]
    board = changed(blocks=[*ORDERS["blocks"], *({**block, "id": f"extra-{i}"} for i in range(5))])
    assert problems(board) == ["board.blocks has 11 items; it takes 2 to 10"]


def test_an_unknown_field_is_named() -> None:
    board = changed(colour="red")
    assert problems(board) == ["board has fields it does not take: colour"]


def test_a_step_to_nothing_names_the_missing_end() -> None:
    board = changed()
    board["path"]["steps"][0]["to"] = "ghost"
    assert problems(board) == ["path step 1 to names 'ghost', which is no block or part"]


def test_waits_for_must_name_an_earlier_step() -> None:
    board = changed()
    board["path"]["steps"][0]["waitsFor"] = 2
    assert problems(board) == ["path step 1: waitsFor 2 is not an earlier step"]


def test_an_id_used_twice_is_refused() -> None:
    board = changed()
    board["blocks"][1]["id"] = board["blocks"][0]["id"]
    assert "id 'app' is used twice; ids are unique across groups, blocks, parts and stories" in problems(board)


def test_a_note_on_a_link_needs_that_link() -> None:
    board = changed(notes=[{"link": {"from": "app", "to": "key"}, "text": "never"}])
    assert problems(board) == ["note 1: no link joins 'app' and 'key'"]


def test_a_note_takes_on_or_link_but_not_both() -> None:
    board = changed(notes=[{"on": "app", "link": {"from": "http", "to": "dedupe"}, "text": "both"}])
    assert problems(board) == ["board.notes[0] needs exactly one of on or link"]


def test_a_part_nothing_reaches_is_named() -> None:
    board = changed()
    board["blocks"][1]["parts"].append({"id": "idle", "shape": "timer", "name": "Idle timer", "role": "Does nothing"})
    assert problems(board) == ["part 'idle' in block 'api' is in no link or step; link it or drop it"]


def test_word_limits_name_the_text_and_the_cap() -> None:
    board = changed(title="An order is written to the log on disk before the shopper ever hears yes from the busy API")
    board["blocks"][0]["name"] = "The shopper's mobile app"
    assert problems(board) == [
        "the title 'An order is written to the log on disk before the shopper ever hears yes from the busy API'"
        " has 19 words; use at most 18",
        "'app' name \"The shopper's mobile app\" has 4 words; use at most 3",
    ]


def test_a_badge_may_carry_its_detail() -> None:
    board = changed()
    board["blocks"][1]["badges"] = [{"tone": "ask", "text": "2", "detail": "Two retries race on one order id."}]
    assert problems(board) == []


def test_check_raises_with_every_problem() -> None:
    with pytest.raises(BoardError) as raised:
        check(changed(blocks=[]))
    assert raised.value.problems == ["board.blocks has 0 items; it takes 2 to 10"]
