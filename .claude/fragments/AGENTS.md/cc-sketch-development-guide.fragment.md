# cc-sketch Development Guide

cc-sketch turns code and its context into one hand-drawn board that says how a system works: a one-claim title, a numbered main path drawn heavier than everything else, boxes that say what they do and what they hold, boundaries that say who owns what, and sticky notes carrying the numbers and the catch. The CLI is `cc-sketch`, run with `uv run cc-sketch`.

## Ground rules

**1. The board JSON is the whole interface.** `cc_sketch/board.schema.json` is the one definition of a board. The renderer, the checks and the generator take only board JSON, and other tools (cc-unichat, cc-present) consume the package rather than copying the schema or the renderer. A field a consumer needs is added here, in the schema, the checks and the renderer together.

**2. The renderer owns every position.** A board never carries coordinates or sizes. Layout comes from the order blocks are listed in and their kinds, so the same board lands on the same coordinates in a browser, in a PNG and in the SVG golden.

**3. The rules are prose the model reads, and the checks enforce only what a rule can state exactly.** `cc_sketch/rules.md` is both the generator's instructions and the doc a person reads. `board.py` enforces the schema, references and word caps; it never judges taste. A rule a model keeps breaking gets a check with a message that says how to fix it, since the message is what the repair round reads.

**4. Nothing is left out silently.** `make` hands the model every text file it can read and names every file it left out and why. The model reads code with its own tools; nothing is truncated.

**5. Drawing and layout live in JavaScript under `cc_sketch/site/`; Python stays small.** `board.js` started from yasyf/cc-present's `system-map.js` and is now owned here. Fonts and roughjs are vendored beside it, so a board draws with no network.

**6. Unit tests make no model call.** CI grades the schema checks, the generator's decisions with the model stubbed, the drawing in headless Chrome (layout determinism and an SVG golden), and the renderer's own geometry audit: `bun scripts/board.ts` draws every board under `tests/fixtures/` at four window sizes and fails on any overlap. A real-model run is a local `uv run cc-sketch make` over real code, looked at in a browser.

## Repository Structure

```
cc-sketch/
├── cc_sketch/
│   ├── board.schema.json # The board: the one schema every consumer validates against
│   ├── board.py          # Schema, reference and word-cap checks, with messages a model can act on
│   ├── render.py         # A self-contained page, a PNG or the SVG, drawn by headless Chrome
│   ├── make.py           # Hands a model the code and context, checks its board, repairs it once
│   ├── rules.md          # What makes a board work: the generator's rules and the doc
│   ├── prompt.md         # The generator's task prompt; repair.md is its one repair round
│   ├── config.toml       # The model and effort make uses by default
│   ├── site/             # board.js (layout and drawing), sketch.js, rough.js, page.html, fonts/
│   └── cli.py            # cc-sketch check, render and make
├── examples/         # Boards that draw, used by tests and docs
├── scripts/          # board.ts: the geometry audit over tests/fixtures/ at four window sizes
├── tests/            # Pytest suite; golden/ holds the SVG golden, fixtures/ the dense boards the audit draws
├── .github/          # GitHub Actions workflows
├── AGENTS.md         # Rendered by cc-guides from .claude/fragments/AGENTS.md/
└── README.md         # Project overview
```
