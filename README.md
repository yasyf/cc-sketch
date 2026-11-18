# cc-sketch

**One hand-drawn board that says how a system works, drawn from its code.**
Claude reads the code and every piece of context you give it, then fills a typed board. The board has a title that states the design, one numbered main path, boxes that say what they do and hold, boundaries that say who owns what, and notes carrying the numbers and the catch.

[![PyPI](https://img.shields.io/pypi/v/cc-sketch.svg)](https://pypi.org/project/cc-sketch/)
[![CI](https://img.shields.io/github/actions/workflow/status/yasyf/cc-sketch/ci.yml?branch=main&label=ci)](https://github.com/yasyf/cc-sketch/actions/workflows/ci.yml)
[![License: PolyForm-Noncommercial-1.0.0](https://img.shields.io/badge/License-PolyForm--Noncommercial--1.0.0-blue.svg)](https://github.com/yasyf/cc-sketch/blob/main/LICENSE)

<img src="docs/assets/orders.png" alt="A board: an order is on disk before the shopper hears yes, with a numbered blue path from the shop app through the orders API to the order log and back" width="760">

## Get started

```bash
uvx cc-sketch make path/to/service \
  --context path/to/AGENTS.md -o board.json
uvx cc-sketch render board.json --html board.html --png board.png
```

`make` runs `claude -p` with the latest Opus at high effort, which reads the code with its own tools for a few minutes. It names every file it left out (binaries) and the cost when it is done.

Driving with an agent? Paste this:

```text
Install the sketch skill from yasyf/cc-skills, then draw a board of how <this service> works with cc-sketch make, passing its AGENTS.md and design doc as --context, and show me the PNG.
```

## Use cases

### Explain a service to someone who has not read it

Point `make` at the service's directory and hand it the repo's own docs. The board leads with the claim ("Go CLI keeps JSON records on the Mac; launch waits for Sprite install, tailnet join, Orca pairing"), numbers the launch path, and pins the limits the code sets ("8 GiB memory cap; 6.5 GiB disk reserve") on the box they belong to.

### Narrow it to one question

```bash
cc-sketch make server/ --question "how a write becomes durable" -o durable.json
```

The spine becomes that journey, and the stories walk the crash and recovery paths around it.

### Draw a board by hand, or from another tool

A board is JSON against [`cc_sketch/board.schema.json`](cc_sketch/board.schema.json); [`examples/orders.json`](examples/orders.json) is a complete one. `cc-sketch check board.json` names every problem and how to fix it. Python callers use the package directly:

```python
import cc_sketch

cc_sketch.check(board)  # raises BoardError with every problem
html = cc_sketch.page(board)  # one self-contained interactive page
await cc_sketch.png(board, Path("board.png"))  # the same drawing as an image
```

A browser app serves `cc_sketch.SITE` and calls `mount(host, board)` from `sketch.js`, which draws with no network.

## What makes a board work

[`cc_sketch/rules.md`](cc_sketch/rules.md) is both the generator's instructions and the guide for writing one by hand. In short:

- The title is the claim.
- One spine of three to five numbered steps is drawn heavier than everything else.
- Every box says what it does and what it holds, and there are at most eight.
- Groups say whose machine, process or account each box is in.
- At most three notes carry the numbers and the catch where they bite.
- The likeliest gaps are badges whose detail opens on a tap.

## Interactions

- Tap a numbered step to highlight its arrow and the two boxes it joins.
- Tap a box to open it and see its parts; tap a badge to read its detail.
- Story chips walk other journeys: a crash, a retry, a recovery.
- On a phone the board lays out tall; drag to see the rest, or tap Fit.

Status: early. The renderer started from yasyf/cc-present's `system-map.js`; cc-present vendors it from here.

Licensed under [PolyForm Noncommercial 1.0.0](LICENSE).
