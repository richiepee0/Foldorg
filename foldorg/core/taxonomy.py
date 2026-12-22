from __future__ import annotations

import os
from pathlib import Path
from threading import Event

from foldorg.core.scan_cancellation import raise_if_cancelled

EXTENSION_CATEGORIES: dict[str, str] = {
    # Presentations
    ".ppt": "Presentations", ".pptx": "Presentations", ".pptm": "Presentations", ".odp": "Presentations", ".key": "Presentations",
    # Images
    ".png": "Images", ".jpg": "Images", ".jpeg": "Images", ".gif": "Images", ".bmp": "Images", ".tif": "Images", ".tiff": "Images", ".webp": "Images", ".svg": "Images", ".heic": "Images", ".ico": "Images", ".psd": "Images",
    # Audio
    ".mp3": "Audio", ".wav": "Audio", ".m4a": "Audio", ".flac": "Audio", ".aac": "Audio", ".ogg": "Audio", ".wma": "Audio", ".aiff": "Audio", ".mid": "Audio", ".midi": "Audio",
    # Video
    ".mp4": "Videos", ".mov": "Videos", ".avi": "Videos", ".mkv": "Videos", ".wmv": "Videos", ".webm": "Videos", ".m4v": "Videos", ".mpeg": "Videos", ".mpg": "Videos", ".3gp": "Videos",
    # Documents
    ".doc": "Documents", ".docx": "Documents", ".docm": "Documents", ".odt": "Documents", ".rtf": "Documents", ".txt": "Documents", ".md": "Documents", ".pages": "Documents", ".tex": "Documents",
    # Spreadsheets
    ".xls": "Spreadsheets", ".xlsx": "Spreadsheets", ".xlsm": "Spreadsheets", ".xlsb": "Spreadsheets", ".csv": "Spreadsheets", ".tsv": "Spreadsheets", ".ods": "Spreadsheets", ".numbers": "Spreadsheets",
    # PDF
    ".pdf": "PDFs",
    # Archives
    ".zip": "Archives", ".rar": "Archives", ".7z": "Archives", ".tar": "Archives", ".gz": "Archives", ".bz2": "Archives", ".xz": "Archives", ".zst": "Archives",
    # Code and scripts
    ".py": "Code", ".js": "Code", ".ts": "Code", ".jsx": "Code", ".tsx": "Code", ".html": "Code", ".css": "Code", ".scss": "Code", ".json": "Code", ".xml": "Code", ".yaml": "Code", ".yml": "Code", ".toml": "Code", ".ini": "Code", ".c": "Code", ".cpp": "Code", ".h": "Code", ".hpp": "Code", ".java": "Code", ".cs": "Code", ".go": "Code", ".rs": "Code", ".php": "Code", ".rb": "Code", ".sh": "Code", ".bat": "Code", ".ps1": "Code", ".sql": "Code",
    # Fonts and 3D assets
    ".ttf": "Fonts", ".otf": "Fonts", ".woff": "Fonts", ".woff2": "Fonts", ".eot": "Fonts",
    ".obj": "3D Models", ".stl": "3D Models", ".fbx": "3D Models", ".blend": "3D Models", ".gltf": "3D Models", ".glb": "3D Models", ".dae": "3D Models",
    # Installers and disk images
    ".exe": "Installers", ".msi": "Installers", ".msix": "Installers", ".appx": "Installers", ".apk": "Installers", ".dmg": "Installers", ".pkg": "Installers",
    ".iso": "Disk Images", ".img": "Disk Images", ".vhd": "Disk Images", ".vhdx": "Disk Images",
}


def category_for_extension(extension: str) -> str | None:
    return EXTENSION_CATEGORIES.get(extension.lower())


def _destination_key(value: str) -> str:
    return os.path.normcase(value.replace("/", os.sep)).casefold()


def build_taxonomy_plan(root_folder: str, files: list[dict], cancel_event: Event | None = None) -> dict:
    """Build deterministic suggestions only; this function does not alter files."""
    root = Path(root_folder).resolve()
    moves: list[dict] = []
    conflicts: list[dict] = []
    uncategorized: list[str] = []
    category_counts: dict[str, int] = {}
    destination_sources: dict[str, str] = {}

    for record in sorted(files, key=lambda item: (item["relative_path"].casefold(), item["relative_path"])):
        raise_if_cancelled(cancel_event)
        source_rel = record["relative_path"]
        category = category_for_extension(record.get("extension", ""))
        if category is None:
            uncategorized.append(source_rel)
            continue

        category_counts[category] = category_counts.get(category, 0) + 1
        source_parts = Path(source_rel).parts
        if source_parts and source_parts[0].casefold() == category.casefold():
            continue

        destination_rel = (Path(category) / Path(source_rel)).as_posix()
        source_abs = (root / Path(source_rel)).resolve()
        destination_abs = (root / Path(destination_rel)).resolve()
        if root not in source_abs.parents or root not in destination_abs.parents:
            conflicts.append({"source": source_rel, "category": category, "destination": destination_rel, "reason": "The proposed path is outside the selected folder."})
            continue

        key = _destination_key(destination_rel)
        if key in destination_sources:
            conflicts.append({"source": source_rel, "category": category, "destination": destination_rel, "reason": f"Destination collides with {destination_sources[key]}."})
            continue
        destination_sources[key] = source_rel

        if destination_abs.exists():
            conflicts.append({"source": source_rel, "category": category, "destination": destination_rel, "reason": "Destination already exists. Foldorg will not overwrite it."})
            continue
        if destination_abs.parent.exists() and not destination_abs.parent.is_dir():
            conflicts.append({"source": source_rel, "category": category, "destination": destination_rel, "reason": "A file already occupies the proposed destination folder path."})
            continue

        moves.append({
            "source": source_rel,
            "destination": destination_rel,
            "category": category,
            "reason": f"Categorize {record.get('extension') or 'file'} under {category}.",
        })

    raise_if_cancelled(cancel_event)
    return {
        "moves": moves,
        "conflicts": conflicts,
        "uncategorized": uncategorized,
        "category_counts": dict(sorted(category_counts.items(), key=lambda pair: pair[0].casefold())),
        "categorized_file_count": sum(category_counts.values()),
        "move_count": len(moves),
        "conflict_count": len(conflicts),
        "uncategorized_count": len(uncategorized),
    }
