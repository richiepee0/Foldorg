from __future__ import annotations
import hashlib
from collections import defaultdict
from pathlib import Path
from threading import Event
from typing import Callable
from foldorg.core.scan_cancellation import raise_if_cancelled

ProgressCallback = Callable[[str], None]

def _sha256_file(path: Path, chunk_size: int = 1024 * 1024,
                 cancel_event: Event | None = None) -> str:
    """Hash a file in chunks and check cancellation between chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        while True:
            raise_if_cancelled(cancel_event)
            chunk = file_handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    raise_if_cancelled(cancel_event)
    return digest.hexdigest()

def detect_duplicates(root_folder: str, files: list[dict],
                      progress_callback: ProgressCallback | None = None,
                      cancel_event: Event | None = None) -> dict:
    """Find exact duplicates. Files are hashed only when their sizes match."""
    root = Path(root_folder).resolve()
    size_buckets: dict[int, list[dict]] = defaultdict(list)
    for record in files:
        raise_if_cancelled(cancel_event)
        size_buckets[int(record["size_bytes"])].append(record)
    candidates = [record for bucket in size_buckets.values() if len(bucket) > 1 for record in bucket]
    raise_if_cancelled(cancel_event)
    if progress_callback:
        progress_callback(f"Checking duplicate candidates with SHA-256 ({len(candidates)} files)…")
    hash_buckets: dict[tuple[int, str], list[str]] = defaultdict(list)
    hash_errors: list[dict] = []
    checked = 0
    for record in sorted(candidates, key=lambda item: (item["relative_path"].casefold(), item["relative_path"])):
        raise_if_cancelled(cancel_event)
        path = (root / Path(record["relative_path"])).resolve()
        try:
            if root not in path.parents or not path.is_file():
                raise OSError("File is missing or is no longer inside the selected folder.")
            current_size = path.stat().st_size
            if current_size != int(record["size_bytes"]):
                raise OSError("File changed after the inventory scan.")
            file_hash = _sha256_file(path, cancel_event=cancel_event)
            hash_buckets[(current_size, file_hash)].append(record["relative_path"])
            checked += 1
        except (OSError, PermissionError) as exc:
            hash_errors.append({"relative_path": record["relative_path"], "error": str(exc)})
    raise_if_cancelled(cancel_event)
    groups = []
    for (size_bytes, file_hash), paths in hash_buckets.items():
        if len(paths) >= 2:
            groups.append({
                "group_id": file_hash[:12].upper(), "sha256": file_hash,
                "size_bytes": size_bytes,
                "files": sorted(paths, key=lambda value: (value.casefold(), value)),
            })
    groups.sort(key=lambda group: (group["files"][0].casefold(), group["sha256"]))
    return {
        "groups": groups, "duplicate_group_count": len(groups),
        "duplicate_file_count": sum(len(group["files"]) for group in groups),
        "candidate_file_count": len(candidates), "hashed_file_count": checked,
        "hash_errors": hash_errors,
    }
