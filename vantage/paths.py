"""Filesystem locations used by the VANTAGE pipeline.

The GRID hackathon data is proprietary and is *never* stored inside this
repository. Point ``STL_DATA_DIR`` at a local clone of
``cloud9esports/stl-hackathon-2026-grid-starter`` (default: a sibling folder of
the repo). Derived caches live in ``cache/`` which is git-ignored.
"""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    env = os.environ.get("STL_DATA_DIR")
    if env:
        return Path(env).expanduser().resolve()
    return (REPO_ROOT.parent / "stl-hackathon-2026-grid-starter").resolve()


def cache_dir() -> Path:
    env = os.environ.get("VANTAGE_CACHE")
    if env:
        return Path(env).expanduser().resolve()
    return (REPO_ROOT / "cache").resolve()


def val_dir() -> Path:
    return data_dir() / "val"


def supplement_dir() -> Path:
    return data_dir() / "val-ability-supplements"


def meta_dir() -> Path:
    return data_dir() / "meta"
