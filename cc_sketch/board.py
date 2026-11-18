from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

SCHEMA: dict[str, Any] = json.loads((Path(__file__).parent / "board.schema.json").read_text())
STORES = {"store", "log"}
WORDS = {"title": 18, "name": 3, "role": 6, "say": 6, "label": 4, "note": 8, "story": 2}
MOST_ARROWS = 12
MOST_BLOCKS = 8


class BoardError(ValueError):
    """A board that cannot draw, carrying every problem found in it."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def check(board: Any) -> None:
    """Raise BoardError naming every problem with a board, or return when it draws as given."""
    if found := problems(board):
        raise BoardError(found)


def problems(board: Any) -> list[str]:
    """Every problem with a board: its shape against the schema, then its references, then the drawing rules."""
    if shape := list(conforms(board, SCHEMA, "board")):
        return shape
    return [*references(board), *rules(board)]


def conforms(value: Any, schema: Mapping[str, Any], at: str) -> Iterator[str]:
    if "$ref" in schema:
        yield from conforms(value, SCHEMA["$defs"][schema["$ref"].rsplit("/", 1)[1]], at)
        return
    if "const" in schema and value != schema["const"]:
        yield f"{at} is {value!r}, not {schema['const']!r}"
    if "enum" in schema and value not in schema["enum"]:
        yield f"{at} is {value!r}, not one of {', '.join(map(str, schema['enum']))}"
    if "oneOf" in schema and sum(set(s["required"]) <= set(value) for s in schema["oneOf"]) != 1:
        yield f"{at} needs exactly one of {' or '.join(s['required'][0] for s in schema['oneOf'])}"
    match schema.get("type"), value:
        case "object", dict():
            yield from fields(value, schema, at)
        case "array", list():
            if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", len(value)):
                yield f"{at} has {len(value)} items; it takes {schema.get('minItems', 0)} to {schema['maxItems']}"
            for i, item in enumerate(value):
                yield from conforms(item, schema["items"], f"{at}[{i}]")
        case "string", str():
            if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", len(value)):
                most = schema["maxLength"]
                yield f"{at} {value!r} has {len(value)} characters; it takes {schema.get('minLength', 0)} to {most}"
            if "pattern" in schema and not re.fullmatch(schema["pattern"], value):
                yield f"{at} {value!r} is not lowercase letters, digits and dashes starting with a letter"
        case "integer", int() if not isinstance(value, bool):
            if not schema.get("minimum", value) <= value <= schema.get("maximum", value):
                yield f"{at} is {value}; it takes {schema['minimum']} to {schema['maximum']}"
        case "boolean", bool():
            pass
        case None, _:
            pass
        case kind, _:
            yield f"{at} is {type(value).__name__}, not {kind}"


def fields(value: Mapping[str, Any], schema: Mapping[str, Any], at: str) -> Iterator[str]:
    known = schema.get("properties", {})
    for name in schema.get("required", ()):
        if name not in value:
            yield f"{at} needs {name}"
    if schema.get("additionalProperties") is False and (extra := sorted(set(value) - set(known))):
        yield f"{at} has fields it does not take: {', '.join(extra)}"
    if not schema.get("minProperties", 0) <= len(value) <= schema.get("maxProperties", len(value)):
        yield f"{at} takes exactly one of {', '.join(known)}"
    for name, each in value.items():
        if name in known:
            yield from conforms(each, known[name], f"{at}.{name}")


def references(board: Mapping[str, Any]) -> list[str]:
    out: list[str] = []
    groups, blocks, links = board.get("groups", []), board["blocks"], board.get("links", [])
    stories, steps = board.get("stories", []), board.get("path", {}).get("steps", [])
    kinds: dict[str, str] = {}
    owner: dict[str, str] = {}
    named = [(g["id"], "group") for g in groups] + [(s["id"], "story") for s in stories]
    for b in blocks:
        named += [(b["id"], "block"), *((p["id"], "part") for p in b.get("parts", []))]
        owner |= {b["id"]: b["id"], **{p["id"]: b["id"] for p in b.get("parts", [])}}
    for id, kind in named:
        if id in kinds:
            out.append(f"id {id!r} is used twice; ids are unique across groups, blocks, parts and stories")
        kinds.setdefault(id, kind)
    machines = {g["id"] for g in groups if g.get("kind") == "machine"}
    for g in groups:
        if g.get("kind") == "process" and g.get("in") not in machines:
            out.append(f"group {g['id']!r}: a process group's in names the machine group it runs on")
        if g.get("kind") != "process" and "in" in g:
            out.append(f"group {g['id']!r}: only a process group takes in")

    def drawn(where: str, id: str) -> None:
        if kinds.get(id) not in ("block", "part"):
            out.append(f"{where} names {id!r}, which is no block or part")

    for b in blocks:
        if "group" in b and kinds.get(b["group"]) != "group":
            out.append(f"block {b['id']!r}: group {b['group']!r} is no group")
        if b["kind"] in STORES and "medium" not in b:
            out.append(f"block {b['id']!r}: a {b['kind']} block needs a medium")
        if b["kind"] not in STORES and (wrong := [f for f in ("medium", "tag", "contents") if f in b]):
            out.append(f"block {b['id']!r}: only store and log blocks take {', '.join(wrong)}")
        for p in b.get("parts", []):
            if (p["shape"] == "store") != ("medium" in p) or "tag" in p and p["shape"] != "store":
                out.append(f"part {p['id']!r}: a store part takes a medium and a tag, and no other part does")
    for i, link in enumerate(links, 1):
        drawn(f"link {i} from", link["from"])
        drawn(f"link {i} to", link["to"])
        ends = {link["from"], link["to"]}
        if len(ends) == 1 or len({owner.get(e) for e in ends}) == 1 and ends & set(owner.values()):
            out.append(f"link {i} joins {link['from']!r} to itself or to one of its own parts")
    for i, step in enumerate(steps, 1):
        drawn(f"path step {i} from", step["from"])
        drawn(f"path step {i} to", step["to"])
        if "waitsFor" in step and not 1 <= step["waitsFor"] < i:
            out.append(f"path step {i}: waitsFor {step['waitsFor']} is not an earlier step")
        if "mark" in step:
            out.append(f"path step {i}: mark belongs on story steps only")
    for s in stories:
        for i, step in enumerate(s["steps"], 1):
            drawn(f"story {s['id']!r} step {i} from", step["from"])
            drawn(f"story {s['id']!r} step {i} to", step["to"])
            if "waitsFor" in step:
                out.append(f"story {s['id']!r} step {i}: waitsFor belongs on the main path only")
    if twice := [label for label, n in Counter(s["label"] for s in stories).items() if n > 1]:
        out.append(f"story labels used twice: {', '.join(twice)}")
    for i, note in enumerate(board.get("notes", []), 1):
        if "on" in note:
            drawn(f"note {i} on", note["on"])
            continue
        a, z = note["link"]["from"], note["link"]["to"]
        if not any({link["from"], link["to"]} == {a, z} for link in links):
            out.append(f"note {i}: no link joins {a!r} and {z!r}")
    start = board.get("start", {})
    if "story" in start and kinds.get(start["story"]) != "story":
        out.append(f"start names {start['story']!r}, which is no story")
    if "block" in start and not any(
        b["id"] == start["block"] and (b.get("parts") or b.get("contents")) for b in blocks
    ):
        out.append(f"start names {start['block']!r}, which is no block with parts to open")
    used = {
        end
        for each in [*links, *steps, *(t for s in stories for t in s["steps"])]
        for end in (each["from"], each["to"])
    }
    for b in blocks:
        for p in b.get("parts", []):
            if p["id"] not in used:
                out.append(f"part {p['id']!r} in block {b['id']!r} is in no link or step; link it or drop it")
    arrows = {
        (*sorted((owner[link["from"]], owner[link["to"]])), link.get("style", "sync"))
        for link in links
        if link["from"] in owner and link["to"] in owner and owner[link["from"]] != owner[link["to"]]
    }
    if len(arrows) > MOST_ARROWS:
        out.append(f"the links draw {len(arrows)} arrows between blocks; keep it to {MOST_ARROWS}")
    return out


def rules(board: Mapping[str, Any]) -> list[str]:
    out: list[str] = []

    def capped(where: str, text: str, most: int) -> None:
        if (n := len(text.split())) > most:
            out.append(f"{where} {text!r} has {n} words; use at most {most}")

    capped("the title", board["title"], WORDS["title"])
    if (n := len(board["blocks"])) > MOST_BLOCKS:
        out.append(f"the board has {n} blocks; draw at most {MOST_BLOCKS}: merge two that are one thing or drop one")
    for b in board["blocks"]:
        for each in [b, *b.get("parts", [])]:
            capped(f"{each['id']!r} name", each["name"], WORDS["name"])
            capped(f"{each['id']!r} role", each["role"], WORDS["role"])
    for i, link in enumerate(board.get("links", []), 1):
        capped(f"link {i} label", link.get("label", ""), WORDS["label"])
    for i, step in enumerate(board.get("path", {}).get("steps", []), 1):
        capped(f"path step {i} say", step["say"], WORDS["say"])
    for s in board.get("stories", []):
        capped(f"story {s['id']!r} label", s["label"], WORDS["story"])
        for i, step in enumerate(s["steps"], 1):
            capped(f"story {s['id']!r} step {i} say", step["say"], WORDS["say"])
    for i, note in enumerate(board.get("notes", []), 1):
        capped(f"note {i}", note["text"], WORDS["note"])
    return out
