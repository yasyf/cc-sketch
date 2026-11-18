from __future__ import annotations

import asyncio
import base64
import html
import json
import os
import re
import shutil
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .board import check

SITE = Path(__file__).parent / "site"
FONTS = (("Shantell Sans", "shantell-sans"), ("Geist", "geist"))
LATIN_EXT = (
    "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF,"
    " U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF"
)
WIDTH = 1200
SCALE = 2
CHROME_SECONDS = 60
CHROME_APPS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
)
CHROME_NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome")
DRAWN = re.compile(r'<html[^>]*\bdata-drawn="([^"]*)"')
SIZE = re.compile(r"(\d+)x(\d+)")
SVG = re.compile(r"<svg\b.*?</svg>", re.S)
PAGE = (SITE / "page.html").read_text()


class RenderError(Exception):
    """Chrome could not draw a board."""


def page(board: Mapping[str, Any], *, width: int | None = None) -> str:
    """A self-contained HTML page that draws the board: interactive at full height, or still at ``width`` pixels."""
    check(board)
    return PAGE.format(
        print="" if width is None else " data-print",
        title=html.escape(board["title"]),
        faces=faces(),
        width=width or WIDTH,
        board=json.dumps(board if width is None else {k: v for k, v in board.items() if k != "start"}).replace(
            "</", "<\\/"
        ),
        rough=packed(SITE / "rough.js"),
        renderer=packed(SITE / "board.js"),
    )


def faces() -> str:
    return "\n".join(
        f'@font-face{{font-family:"{family}";font-weight:400 700;font-display:block;'
        f'src:url(data:font/woff2;base64,{packed(SITE / "fonts" / f"{file}-{part}.woff2")}) format("woff2");'
        f"{f'unicode-range:{LATIN_EXT};' if part == 'latin-ext' else ''}}}"
        for family, file in FONTS
        for part in ("latin", "latin-ext")
    ) + (
        f'\n@font-face{{font-family:"Noto Sans Symbols 2";font-display:block;unicode-range:U+2713,U+2717;'
        f'src:url(data:font/woff2;base64,{packed(SITE / "fonts" / "noto-symbols-marks.woff2")}) format("woff2")}}'
    )


def packed(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


async def png(board: Mapping[str, Any], out: Path, width: int = WIDTH) -> Path:
    """Draw the board at ``width`` CSS pixels and save it as a PNG at twice that resolution."""
    with tempfile.TemporaryDirectory(prefix="cc-sketch-") as scratch:
        drawn = Path(scratch) / "board.html"
        drawn.write_text(page(board, width=width))
        w, h = size(await headless(drawn, Path(scratch), f"--window-size={width},{width}", "--dump-dom"))
        shot = Path(scratch) / "shot.png"
        await headless(
            drawn,
            Path(scratch),
            f"--window-size={w},{h}",
            f"--force-device-scale-factor={SCALE}",
            f"--screenshot={shot}",
        )
        if not shot.is_file():
            raise RenderError("Chrome wrote no screenshot of the board")
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(shot, out)
    return out


async def svg(board: Mapping[str, Any], width: int = WIDTH) -> str:
    """The board's drawing at ``width`` CSS pixels, as the SVG markup Chrome laid out."""
    with tempfile.TemporaryDirectory(prefix="cc-sketch-") as scratch:
        drawn = Path(scratch) / "board.html"
        drawn.write_text(page(board, width=width))
        dom = await headless(drawn, Path(scratch), f"--window-size={width},{width}", "--dump-dom")
        size(dom)
        return max(SVG.findall(dom), key=len)


def size(dom: str) -> tuple[int, int]:
    if not (drawn := DRAWN.search(dom)):
        raise RenderError("Chrome gave no verdict on the board")
    if not (found := SIZE.fullmatch(said := html.unescape(drawn[1]))):
        raise RenderError(said)
    return int(found[1]), int(found[2])


async def headless(page: Path, scratch: Path, *args: str) -> str:
    process = await asyncio.create_subprocess_exec(
        chrome(),
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--hide-scrollbars",
        "--allow-file-access-from-files",
        f"--user-data-dir={tempfile.mkdtemp(dir=scratch)}",
        "--virtual-time-budget=15000",
        *args,
        page.as_uri(),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(CHROME_SECONDS):
            out, err = await process.communicate()
    except TimeoutError:
        process.kill()
        raise RenderError(f"Chrome took over {CHROME_SECONDS} s to draw the board") from None
    if process.returncode and not out:
        raise RenderError(" ".join(err.decode().split()) or f"Chrome exited {process.returncode}")
    return out.decode()


def chrome() -> str:
    found = os.environ.get("CHROME") or next((app for app in CHROME_APPS if Path(app).exists()), None)
    if found := found or next(filter(None, map(shutil.which, CHROME_NAMES)), None):
        return found
    raise RenderError("no Chrome or Chromium here; install Google Chrome or set CHROME to one")
