from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import click

from . import board, make, render


@click.group()
@click.version_option(package_name="cc-sketch")
def main() -> None:
    """Turns code and its context into one hand-drawn board that says how the system works."""


@main.command("check")
@click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
def check_command(path: Path) -> None:
    """Print every problem with a board JSON file, exiting 1 when it has any."""
    if found := board.problems(json.loads(path.read_text())):
        click.echo("\n".join(found))
        sys.exit(1)


@main.command("render")
@click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--html", "html_out", type=click.Path(dir_okay=False, path_type=Path), help="Write an interactive page.")
@click.option("--png", "png_out", type=click.Path(dir_okay=False, path_type=Path), help="Write a still image.")
@click.option("--width", default=render.WIDTH, show_default=True, help="Width of the image in CSS pixels.")
def render_command(path: Path, html_out: Path | None, png_out: Path | None, width: int) -> None:
    """Draw a board JSON file as an interactive page, a PNG, or both."""
    if not html_out and not png_out:
        raise click.UsageError("give --html, --png or both")
    drawn = json.loads(path.read_text())
    try:
        if html_out:
            html_out.write_text(render.page(drawn))
        if png_out:
            asyncio.run(render.png(drawn, png_out, width))
    except board.BoardError as error:
        raise click.ClickException("\n".join(error.problems)) from None


@main.command("make")
@click.argument("paths", nargs=-1, required=True, type=click.Path(exists=True, path_type=Path))
@click.option("--context", "context", multiple=True, help="A file, or text, the board must account for. Repeatable.")
@click.option("--question", help="What the board should explain, when it is narrower than the whole system.")
@click.option("--model", default=make.CONFIG["model"], show_default=True, help="The Claude model that reads the code.")
@click.option("--effort", default=make.CONFIG["effort"], show_default=True, help="The model's effort level.")
@click.option(
    "-o", "--out", required=True, type=click.Path(dir_okay=False, path_type=Path), help="Board JSON to write."
)
def make_command(
    paths: tuple[Path, ...], context: tuple[str, ...], question: str | None, model: str, effort: str, out: Path
) -> None:
    """Have a model read the code at PATHS and every piece of context, and write the board it draws."""
    try:
        made = asyncio.run(make.make(paths, context, question, model=model, effort=effort))
    except make.MakeError as error:
        raise click.ClickException(str(error)) from None
    out.write_text(json.dumps(made.board, indent=2) + "\n")
    left = len(made.tree.skipped)
    click.echo(
        f"wrote {out}: {len(made.board['blocks'])} blocks from {len(made.tree.lines)} files"
        f"{f', {left} left out as binary' if left else ''}"
        f"{', after one repair' if made.repaired else ''}; ${made.cost:.2f}",
        err=True,
    )
