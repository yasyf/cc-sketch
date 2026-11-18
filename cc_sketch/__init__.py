"""Turns code and its context into one hand-drawn board that says how the system works."""

from __future__ import annotations

from .board import SCHEMA, BoardError, check, problems
from .render import SITE, RenderError, page, png, svg
