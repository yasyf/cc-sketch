from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from cc_sketch import make

ORDERS = json.loads((Path(__file__).parent.parent / "examples" / "orders.json").read_text())

pytestmark = pytest.mark.anyio


@pytest.fixture
def code(tmp_path: Path) -> Path:
    (tmp_path / "server.py").write_text("one\ntwo\nthree\n")
    (tmp_path / "logo.png").write_bytes(b"\x89PNG\0\0data")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "dep.js").write_text("ignored\n")
    return tmp_path


def sourced(code: Path, board: dict[str, Any]) -> dict[str, Any]:
    ons = [b["id"] for b in board["blocks"]] + [f"note-{i}" for i in range(1, len(board.get("notes", [])) + 1)]
    return {"board": board, "sources": [{"on": on, "path": str(code / "server.py"), "line": 2} for on in ons]}


async def test_scan_counts_lines_and_names_what_it_leaves_out(code: Path) -> None:
    tree = await make.scan([code])
    resolved = code.resolve()
    assert tree.lines == {resolved / "server.py": 3}
    assert tree.skipped == {resolved / "logo.png": "binary"}


async def test_a_large_tree_is_listed_by_folder_and_says_so(code: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(make, "LISTED", 0)
    files, left = make.inventory(await make.scan([code]))
    assert files == f"- {code.resolve()}/ (1 files, 3 lines)"
    assert left.startswith("There are 1 text files, listed by folder")
    assert f"- {code.resolve() / 'logo.png'}: binary" in left


async def test_sources_must_land_on_real_lines_and_cover_every_block_and_note(code: Path) -> None:
    tree = await make.scan([code])
    answer = sourced(code, ORDERS)
    answer["sources"][0]["line"] = 9
    answer["sources"][1]["path"] = str(code / "missing.py")
    assert make.unsourced(answer, tree) == [
        f"source 1: {code.resolve() / 'server.py'} has lines 1 to 3, not 9",
        f"source 2: {code.resolve() / 'missing.py'} is not a text file under a code root",
        "app has no source line that shows it",
        "api has no source line that shows it",
    ]


async def test_a_source_on_a_part_backs_its_block(code: Path) -> None:
    tree = await make.scan([code])
    answer = sourced(code, ORDERS)
    answer["sources"][1]["on"] = "dedupe"
    assert make.unsourced(answer, tree) == []


async def test_a_board_that_fails_its_checks_gets_one_repair(code: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    broken = copy.deepcopy(ORDERS)
    broken["blocks"][0]["name"] = "The shopper's mobile app"
    answers = [sourced(code, broken), sourced(code, ORDERS)]
    asked: list[tuple[str, str | None]] = []

    async def claude(prompt: str, scratch: Path, tree: make.Tree, model: str, effort: str, resume: str | None):
        asked.append((prompt, resume))
        return {"session_id": "s-1", "total_cost_usd": 1.5, "structured_output": answers[len(asked) - 1]}

    monkeypatch.setattr(make, "claude", claude)
    made = await make.make([code])
    assert (made.board, made.repaired, made.cost) == (ORDERS, True, 3.0)
    assert asked[1] == (
        make.REPAIR.format(problems="- 'app' name \"The shopper's mobile app\" has 4 words; use at most 3"),
        "s-1",
    )


async def test_a_board_still_broken_after_its_repair_is_refused(code: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    broken = copy.deepcopy(ORDERS)
    broken["blocks"][0]["name"] = "The shopper's mobile app"

    async def claude(prompt: str, scratch: Path, tree: make.Tree, model: str, effort: str, resume: str | None):
        return {"session_id": "s-1", "total_cost_usd": 1.0, "structured_output": sourced(code, broken)}

    monkeypatch.setattr(make, "claude", claude)
    with pytest.raises(make.MakeError, match="still has problems after one repair"):
        await make.make([code])


async def test_context_text_and_files_are_handed_over_whole(code: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    notes = code / "notes.md"
    notes.write_text("the ack waits for fsync\n")
    prompts: list[str] = []

    async def claude(prompt: str, scratch: Path, tree: make.Tree, model: str, effort: str, resume: str | None):
        prompts.append(prompt)
        given = sorted(scratch.glob("context-*"))
        assert [p.read_text() for p in given] == ["the ack waits for fsync\n", "keep it to the write path"]
        return {"session_id": "s-1", "total_cost_usd": 0.0, "structured_output": sourced(code, ORDERS)}

    monkeypatch.setattr(make, "claude", claude)
    await make.make([code], [str(notes), "keep it to the write path"])
    assert "Context to read first:" in prompts[0]
    assert "node_modules" not in prompts[0]
