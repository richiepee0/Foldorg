from __future__ import annotations
import mimetypes
import os
from datetime import datetime
from pathlib import Path
from threading import Event
from typing import Callable
from foldorg.core.scan_cancellation import raise_if_cancelled

ProgressCallback = Callable[[str], None]

def _iso_timestamp(value: float) -> str:
    try:
        return datetime.fromtimestamp(value).astimezone().isoformat(timespec="minutes")
    except (OSError, OverflowError, ValueError):
        return "Unavailable"

def scan_folder(folder_path: str, progress_callback: ProgressCallback | None = None,
                cancel_event: Event | None = None, max_files: int | None = None) -> dict:
    """Inventory file metadata only; cancellation is checked during traversal."""
    root = Path(folder_path).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise ValueError("The selected folder does not exist or is not a directory.")
    raise_if_cancelled(cancel_event)
    records: list[dict] = []
    folders: set[str] = set()
    skipped_items = 0
    if progress_callback:
        progress_callback("Scanning folder and collecting file information…")
    for current_root, dir_names, file_names in os.walk(root, topdown=True, followlinks=False):
        raise_if_cancelled(cancel_event)
        current_path = Path(current_root)
        safe_dirs = []
        for directory in sorted(dir_names, key=lambda value: (value.casefold(), value)):
            raise_if_cancelled(cancel_event)
            directory_path = current_path / directory
            try:
                if directory_path.is_symlink():
                    skipped_items += 1
                    continue
                folders.add(directory_path.relative_to(root).as_posix())
                safe_dirs.append(directory)
            except (OSError, ValueError):
                skipped_items += 1
        dir_names[:] = safe_dirs
        for file_name in sorted(file_names, key=lambda value: (value.casefold(), value)):
            raise_if_cancelled(cancel_event)
            path = current_path / file_name
            try:
                if path.is_symlink() or not path.is_file():
                    skipped_items += 1
                    continue
                stat = path.stat()
                relative_path = path.relative_to(root).as_posix()
                extension = path.suffix.lower()
                guessed_type, _ = mimetypes.guess_type(path.name)
                file_kind = guessed_type or (f"{extension[1:].upper()} file" if extension else "File")
                records.append({
                    "name": path.name, "relative_path": relative_path,
                    "extension": extension, "file_type": file_kind,
                    "size_bytes": stat.st_size,
                    "created_at": _iso_timestamp(stat.st_ctime),
                    "modified_at": _iso_timestamp(stat.st_mtime),
                })
            except (OSError, PermissionError, ValueError):
                skipped_items += 1
            # Stop early so a huge folder is rejected without walking all of it.
            if max_files is not None and len(records) > max_files:
                raise ValueError(
                    f"This folder has more than {max_files} files. "
                    "Choose a smaller folder or one of its subfolders."
                )
    raise_if_cancelled(cancel_event)
    records.sort(key=lambda item: (item["relative_path"].casefold(), item["relative_path"]))
    extension_counts: dict[str, int] = {}
    for item in records:
        label = item["extension"] or "(no extension)"
        extension_counts[label] = extension_counts.get(label, 0) + 1
    return {
        "root": str(root), "files": records, "folder_count": len(folders),
        "file_count": len(records), "total_bytes": sum(item["size_bytes"] for item in records),
        "extension_counts": dict(sorted(extension_counts.items(), key=lambda pair: pair[0].casefold())),
        "skipped_items": skipped_items,
    }
