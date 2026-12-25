"""Save downloaded source files without losing the last good copy."""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path

import polars as pl


def save_if_valid(
    data: bytes, dest: Path, reader: Callable[[Path], pl.DataFrame]
) -> int:
    """Write `data` to `dest` only if `reader` can parse it.

    Raises, leaving `dest` untouched, when parsing fails or when the new file
    holds over 10% fewer rows than the current one (a truncated response).
    Returns the number of rows.
    """
    with tempfile.TemporaryDirectory() as tmp:
        # Same file name: the BCT reader derives the dataset from it.
        candidate = Path(tmp) / dest.name
        candidate.write_bytes(data)
        rows = reader(candidate).height

    if dest.exists():
        current = reader(dest).height
        if rows < 0.9 * current:
            raise ValueError(f"{dest.name}: got {rows} rows, current file has {current}")

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return rows
