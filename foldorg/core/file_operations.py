from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path


def _safe_path(root: Path, relative_path: str) -> Path:
    candidate_text = relative_path.replace("\\", "/")
    candidate = Path(candidate_text)
    if candidate.is_absolute() or any(part == ".." for part in candidate.parts):
        raise ValueError(f"Unsafe relative path: {relative_path}")
    resolved = (root / candidate).resolve()
    if root not in resolved.parents:
        raise ValueError(f"Path escapes the selected folder: {relative_path}")
    return resolved


def _collect_new_destination_directories(root: Path, destinations: list[Path]) -> list[str]:
    """Return destination parent directories that do not exist before this apply."""
    missing: set[str] = set()
    for destination in destinations:
        parent = destination.parent
        while parent != root and root in parent.parents:
            if parent.exists():
                if not parent.is_dir():
                    raise NotADirectoryError(f"A file blocks the destination folder: {parent}")
                break
            missing.add(parent.relative_to(root).as_posix())
            parent = parent.parent
    return sorted(missing, key=lambda value: (value.count("/"), value.casefold()))


def _remove_empty_directories(root: Path, relative_directories: list[str]) -> list[str]:
    """Remove only recorded directories, and only when they are still empty."""
    removed: list[str] = []
    # deepest first so an empty child can be removed before its parent
    for relative in sorted(set(relative_directories), key=lambda value: (value.count("/"), len(value)), reverse=True):
        try:
            relative_path = Path(relative.replace("\\", "/"))
            if relative_path.is_absolute() or any(part in ("", ".", "..") for part in relative_path.parts):
                continue
            directory = root.joinpath(relative_path)
            if root not in directory.absolute().parents:
                continue
            # Do not follow a path component that has since become a symlink.
            cursor = root
            has_symlink = False
            for part in relative_path.parts:
                cursor = cursor / part
                if cursor.is_symlink():
                    has_symlink = True
                    break
            if not has_symlink and directory.is_dir():
                directory.rmdir()  # Fails safely if a user file or folder remains inside.
                removed.append(relative)
        except (OSError, ValueError):
            continue
    return removed


def apply_moves(root_folder: str, operations: list[dict]) -> list[dict]:
    """Apply approved moves transactionally and record directories Foldorg creates."""
    root = Path(root_folder).resolve()
    if not operations:
        raise ValueError("There are no selected moves to apply.")

    prepared = []
    seen_destinations = set()
    for operation in operations:
        source_rel = operation["source"]
        destination_rel = operation["destination"]
        source = _safe_path(root, source_rel)
        destination = _safe_path(root, destination_rel)
        if not source.is_file():
            raise FileNotFoundError(f"Source file is missing: {source_rel}")
        if destination.exists():
            raise FileExistsError(f"Destination already exists: {destination_rel}")
        destination_key = str(destination).casefold()
        if destination_key in seen_destinations:
            raise ValueError(f"Two moves use the same destination: {destination_rel}")
        seen_destinations.add(destination_key)
        prepared.append({
            "source": source,
            "source_rel": source_rel,
            "destination": destination,
            "destination_rel": destination_rel,
        })

    created_directories = _collect_new_destination_directories(
        root, [item["destination"] for item in prepared]
    )

    stage = root / f".foldorg_staging_{uuid.uuid4().hex}"
    stage.mkdir()
    staged = []
    completed = []
    try:
        for index, item in enumerate(prepared):
            temporary = stage / f"{index}_{uuid.uuid4().hex}"
            shutil.move(str(item["source"]), str(temporary))
            staged.append((temporary, item))

        for temporary, item in staged:
            item["destination"].parent.mkdir(parents=True, exist_ok=True)
            if item["destination"].exists():
                raise FileExistsError(f"Destination appeared during apply: {item['destination_rel']}")
            shutil.move(str(temporary), str(item["destination"]))
            completed.append(item)

        stage.rmdir()
        journal = [
            {"source": item["source_rel"], "destination": item["destination_rel"]}
            for item in completed
        ]
        # Store directory-creation metadata once, on the first journal entry, so
        # undo can distinguish Foldorg-created folders from pre-existing folders.
        if journal:
            journal[0]["created_directories"] = created_directories
        # Tidy up folders the moves left empty; undo recreates them.
        _remove_empty_directories(root, [
            parent.relative_to(root).as_posix()
            for item in completed
            for parent in item["source"].parents
            if root in parent.parents
        ])
        return journal

    except Exception:
        for item in reversed(completed):
            current, original = item["destination"], item["source"]
            if current.exists():
                original.parent.mkdir(parents=True, exist_ok=True)
                if not original.exists():
                    shutil.move(str(current), str(original))
        for temporary, item in reversed(staged):
            if temporary.exists():
                original = item["source"]
                original.parent.mkdir(parents=True, exist_ok=True)
                if not original.exists():
                    shutil.move(str(temporary), str(original))
        shutil.rmtree(stage, ignore_errors=True)
        _remove_empty_directories(root, created_directories)
        raise


def undo_moves(root_folder: str, journal: list[dict]) -> list[str]:
    """Reverse the latest batch and remove only empty dirs recorded as new by apply."""
    root = Path(root_folder).resolve()
    if not journal:
        raise ValueError("There is no saved operation to undo.")

    created_directories: list[str] = []
    for item in journal:
        created_directories.extend(item.get("created_directories", []))

    prepared = []
    for item in journal:
        current = _safe_path(root, item["destination"])
        original = _safe_path(root, item["source"])
        if not current.is_file():
            raise FileNotFoundError(f"Cannot undo; moved file is missing: {item['destination']}")
        if original.exists():
            raise FileExistsError(f"Cannot undo because the original location is occupied: {item['source']}")
        prepared.append({
            "current": current,
            "current_rel": item["destination"],
            "original": original,
            "original_rel": item["source"],
        })

    stage = root / f".foldorg_undo_{uuid.uuid4().hex}"
    stage.mkdir()
    staged = []
    restored = []
    try:
        for index, item in enumerate(prepared):
            temporary = stage / f"{index}_{uuid.uuid4().hex}"
            shutil.move(str(item["current"]), str(temporary))
            staged.append((temporary, item))
        for temporary, item in staged:
            item["original"].parent.mkdir(parents=True, exist_ok=True)
            if item["original"].exists():
                raise FileExistsError(f"Original location became occupied: {item['original_rel']}")
            shutil.move(str(temporary), str(item["original"]))
            restored.append(item)
        stage.rmdir()
    except Exception:
        for item in reversed(restored):
            if item["original"].exists():
                item["current"].parent.mkdir(parents=True, exist_ok=True)
                if not item["current"].exists():
                    shutil.move(str(item["original"]), str(item["current"]))
        for temporary, item in reversed(staged):
            if temporary.exists():
                item["current"].parent.mkdir(parents=True, exist_ok=True)
                if not item["current"].exists():
                    shutil.move(str(temporary), str(item["current"]))
        shutil.rmtree(stage, ignore_errors=True)
        raise

    return _remove_empty_directories(root, created_directories)


def save_history(state_path: str, history: list[dict]) -> None:
    """Persist applied operations, oldest first, so each can be undone later."""
    path = Path(state_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"history": history}, indent=2), encoding="utf-8")
    temporary.replace(path)


def load_history(state_path: str) -> list[dict]:
    try:
        data = json.loads(Path(state_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(data, dict):
        return []
    # Earlier versions saved a single operation rather than a list.
    entries = data.get("history", [data])
    return [
        entry for entry in entries
        if isinstance(entry, dict) and entry.get("root") and entry.get("journal")
    ]
