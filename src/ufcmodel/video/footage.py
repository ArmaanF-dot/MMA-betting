"""C0: footage provider. bout_id -> local path or None. Reads a watched folder only; never downloads anything."""
from __future__ import annotations

from pathlib import Path

VIDEO_EXTS = (".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v")
DEFAULT_DIR = Path(__file__).resolve().parents[3] / "video" / "data" / "footage"


def footage_path(bout_id: str, folder: Path | str = DEFAULT_DIR) -> Path | None:
    """Return the file `<folder>/<bout_id>.<ext>` if present and non-empty, else None (missing, never zero)."""
    if not bout_id or "/" in bout_id or "\\" in bout_id or bout_id.startswith("."):
        return None
    folder = Path(folder)
    for ext in VIDEO_EXTS:
        p = folder / f"{bout_id}{ext}"
        if p.is_file() and p.stat().st_size > 0:
            return p
    return None


def has_footage(bout_id: str, folder: Path | str = DEFAULT_DIR) -> bool:
    return footage_path(bout_id, folder) is not None
