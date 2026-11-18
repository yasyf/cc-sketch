# Changelog

All notable changes to this project are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Published to PyPI as `cc-sketch`; run it with `uvx cc-sketch`. Licensed under PolyForm Noncommercial 1.0.0.
- `bun scripts/board.ts` runs the renderer's geometry audit over dense boards at four window sizes in CI.

### Fixed
- Labels, group names and the "waits for step N" caption no longer collide on dense boards or phone widths.

### Changed
- The rules' examples describe the orders example, and say a part must be reached by an arrow.

## [0.1.0] - 2026-11-17

### Added
- The board schema and `cc-sketch check`, which names every problem with how to fix it.
- A hand-drawn renderer with vendored fonts and roughjs: tap a step to highlight it, tap a badge to read its detail, a tall layout on phones, and notes drawn beside the box they are about.
- `cc-sketch render` to a self-contained interactive page or a PNG.
- `cc-sketch make`, which has Claude read the code and context, checks the board and its sources, and repairs it once.

[Unreleased]: https://github.com/yasyf/cc-sketch/compare/v0.1.0...main
[0.1.0]: https://github.com/yasyf/cc-sketch/releases/tag/v0.1.0
