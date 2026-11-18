from __future__ import annotations

import asyncio
import copy
import json
import os
import tempfile
import tomllib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from loguru import logger

from .board import MOST_BLOCKS, SCHEMA, WORDS, problems

HERE = Path(__file__).parent
CAPPED = {
    ("block", "name"): "name",
    ("block", "role"): "role",
    ("part", "name"): "name",
    ("part", "role"): "role",
    ("link", "label"): "label",
    ("step", "say"): "say",
    ("story", "label"): "story",
    ("note", "text"): "note",
}
CONFIG = tomllib.loads((HERE / "config.toml").read_text())["make"]
RULES = (HERE / "rules.md").read_text()
SKIP = {".git", ".jj", "node_modules", "target", ".venv", "venv", "__pycache__", "dist", "build", ".mypy_cache"}
LISTED = 1500
QUESTION = (
    "how this system works: the path that matters most, where its state lives, who owns each piece,"
    " and what is most likely to go wrong"
)
PROMPT = (HERE / "prompt.md").read_text()
REPAIR = (HERE / "repair.md").read_text()


class MakeError(Exception):
    """The model could not produce a board that passes its checks."""


@dataclass(frozen=True)
class Tree:
    roots: tuple[Path, ...]
    lines: dict[Path, int] = field(default_factory=dict)
    skipped: dict[Path, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Made:
    board: dict[str, Any]
    sources: list[dict[str, Any]]
    cost: float
    repaired: bool
    tree: Tree


async def scan(paths: Sequence[Path]) -> Tree:
    """Every file under the given paths a model may read, with line counts, and every file left out with why."""
    tree = Tree(tuple(p.resolve() for p in paths))
    for root in tree.roots:
        for path in [root] if root.is_file() else await listed(root):
            data = path.read_bytes()
            if b"\0" in data[:8192]:
                tree.skipped[path] = "binary"
                continue
            tree.lines[path] = data.count(b"\n") + (not data.endswith(b"\n") and bool(data))
    return tree


async def listed(root: Path) -> list[Path]:
    git = await asyncio.create_subprocess_exec(
        *("git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard", "."),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    tracked, _ = await git.communicate()
    if git.returncode == 0:
        return sorted(p for name in tracked.decode().split("\0") if name and (p := root / name).is_file())
    return sorted(p for p in root.rglob("*") if p.is_file() and not SKIP & set(p.relative_to(root).parts))


def inventory(tree: Tree) -> tuple[str, str]:
    if len(tree.lines) <= LISTED:
        files = "\n".join(f"- {path} ({n} lines)" for path, n in tree.lines.items())
        summarized = ""
    else:
        folders: dict[Path, list[int]] = {}
        for path, n in tree.lines.items():
            folders.setdefault(path.parent, []).append(n)
        files = "\n".join(f"- {folder}/ ({len(ns)} files, {sum(ns)} lines)" for folder, ns in folders.items())
        summarized = f"There are {len(tree.lines)} text files, listed by folder; list a folder with your tools.\n"
    skipped = "".join(f"- {path}: {why}\n" for path, why in tree.skipped.items())
    return files, summarized + (f"\nLeft out, which you cannot read:\n{skipped}" if skipped else "")


def contexts(items: Iterable[str], scratch: Path) -> list[Path]:
    out = []
    for i, item in enumerate(items, 1):
        path = Path(item).expanduser()
        written = scratch / (f"context-{i}-{path.name}" if path.is_file() else f"context-{i}.md")
        written.write_text(path.read_text() if path.is_file() else item)
        out.append(written.resolve())
    return out


def schema() -> dict[str, Any]:
    board = copy.deepcopy({k: v for k, v in SCHEMA.items() if k not in ("$schema", "$id", "$defs")})
    defs = copy.deepcopy(SCHEMA["$defs"])
    board["properties"]["blocks"]["maxItems"] = MOST_BLOCKS
    for text, cap in [(board["properties"]["title"], "title")] + [
        (defs[kind]["properties"][name], cap) for (kind, name), cap in CAPPED.items()
    ]:
        text["description"] = f"At most {WORDS[cap]} words. {text.get('description', '')}".strip()
    source = {
        "type": "object",
        "required": ["on", "path", "line"],
        "additionalProperties": False,
        "properties": {
            "on": {"type": "string", "description": "The id of the block, part or note (note-1, note-2...) it backs."},
            "path": {"type": "string", "description": "Absolute path of a file under a code root."},
            "line": {"type": "integer", "minimum": 1},
        },
    }
    return {
        "type": "object",
        "required": ["board", "sources"],
        "additionalProperties": False,
        "properties": {"board": board, "sources": {"type": "array", "minItems": 1, "items": source}},
        "$defs": defs,
    }


def unsourced(answer: Mapping[str, Any], tree: Tree) -> list[str]:
    board = answer["board"]
    owner = {p["id"]: b["id"] for b in board["blocks"] for p in b.get("parts", [])}
    out = []
    backed = set()
    for i, source in enumerate(answer["sources"], 1):
        path = Path(source["path"]).resolve()
        if (most := tree.lines.get(path)) is None:
            out.append(f"source {i}: {path} is not a text file under a code root")
        elif not 1 <= source["line"] <= most:
            out.append(f"source {i}: {path} has lines 1 to {most}, not {source['line']}")
        else:
            backed.add(owner.get(source["on"], source["on"]))
    wanted = [b["id"] for b in board["blocks"]] + [f"note-{i}" for i in range(1, len(board.get("notes", [])) + 1)]
    return out + [f"{id} has no source line that shows it" for id in wanted if id not in backed]


async def claude(prompt: str, scratch: Path, tree: Tree, model: str, effort: str, resume: str | None) -> dict[str, Any]:
    dirs = sorted({root if root.is_dir() else root.parent for root in tree.roots})
    argv = ["claude", "-p", "--model", model, "--effort", effort, "--output-format", "json"]
    argv += ["--tools", "Read,Grep,Glob", "--strict-mcp-config", "--setting-sources", ""]
    argv += ["--json-schema", json.dumps(schema()), "--append-system-prompt", RULES]
    argv += [arg for root in dirs for arg in ("--add-dir", str(root))]
    argv += ["--resume", resume] if resume else []
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDECODE", "CLAUDE_CODE_SESSION"))}
    process = await asyncio.create_subprocess_exec(
        *argv,
        cwd=scratch,
        env=env,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    out, err = await process.communicate(prompt.encode())
    if process.returncode:
        raise MakeError(f"claude exited {process.returncode}: {err.decode().strip() or out.decode()[-2000:]}")
    said = json.loads(out)
    result = next(e for e in reversed(said) if e.get("type") == "result") if isinstance(said, list) else said
    if result.get("is_error") or "structured_output" not in result:
        raise MakeError(f"claude gave no board: {result.get('result') or result.get('subtype')}")
    return result


async def make(
    paths: Sequence[Path],
    context: Sequence[str] = (),
    question: str | None = None,
    reader: str = "an engineer who knows the field but has not read this code",
    model: str = CONFIG["model"],
    effort: str = CONFIG["effort"],
) -> Made:
    """Have a model read the code and every piece of context, fill a board, and repair it once if a check fails."""
    tree = await scan(paths)
    files, left = inventory(tree)
    for path, why in tree.skipped.items():
        logger.info("left out {}: {}", path, why)
    with tempfile.TemporaryDirectory(prefix="cc-sketch-make-") as scratch:
        given = contexts(context, Path(scratch))
        tree.lines.update({path: len(path.read_text().splitlines()) for path in given})
        listed_context = "".join(f"- {path}\n" for path in given)
        prompt = PROMPT.format(
            reader=reader,
            question=question or QUESTION,
            roots="\n".join(f"- {root}" for root in tree.roots),
            files=files,
            left=left,
            context=f"\nContext to read first:\n{listed_context}" if given else "",
        )
        result = await claude(prompt, Path(scratch), tree, model, effort, None)
        cost, answer = result.get("total_cost_usd", 0.0), result["structured_output"]
        if not (found := [*problems(answer["board"]), *unsourced(answer, tree)]):
            return Made(answer["board"], answer["sources"], cost, False, tree)
        logger.info("the board has {} problems; asking for one repair: {}", len(found), "; ".join(found))
        again = await claude(
            REPAIR.format(problems="\n".join(f"- {p}" for p in found)),
            Path(scratch),
            tree,
            model,
            effort,
            result["session_id"],
        )
        cost, answer = cost + again.get("total_cost_usd", 0.0), again["structured_output"]
        if found := [*problems(answer["board"]), *unsourced(answer, tree)]:
            raise MakeError("the board still has problems after one repair:\n" + "\n".join(found))
        return Made(answer["board"], answer["sources"], cost, True, tree)
