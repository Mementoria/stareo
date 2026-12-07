"""Shared pytest fixtures: the repository's paths, and each print built once per test run."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
DATA = Path(__file__).resolve().parent / 'data'


@pytest.fixture(scope='session')
def repo() -> Path:
    """The repository root."""
    return REPO


@pytest.fixture(scope='session')
def build_print(tmp_path_factory) -> Callable[..., Path]:
    """Build a design with the command line's own code, once per session; return its folder.

    Call it as build_print('spiral') or build_print('sphere', opposite_depth=True).
    """
    from stareo.cli import build

    built: dict[tuple[str, bool], Path] = {}

    def get(design: str, opposite_depth: bool = False) -> Path:
        key = (design, opposite_depth)
        if key not in built:
            out = tmp_path_factory.mktemp(design + ('-opposite' if opposite_depth else ''))
            build(design, out, opposite_depth, None)
            built[key] = out
        return built[key]

    return get
