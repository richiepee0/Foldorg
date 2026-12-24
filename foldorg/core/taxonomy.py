from __future__ import annotations

import re
from pathlib import Path
from threading import Event

from foldorg.core.naming import TIDY_CATEGORIES, clean_name
from foldorg.core.scan_cancellation import raise_if_cancelled

DUPLICATES_FOLDER = "Duplicates"
CODE_CATEGORY = "Code"
_PROJECT_FILES = {
    "package.json", "pyproject.toml", "setup.py", "requirements.txt", "pom.xml", "build.gradle",
    "cargo.toml", "go.mod", "composer.json", "gemfile", "cmakelists.txt", "makefile",
}
_PROJECT_SUFFIXES = (".sln", ".csproj", ".vcxproj")
# A full date such as 2026-09-14, 2026_09_14 or 20260914.
_DATE_IN_NAME = re.compile(r"(?<!\d)((?:19|20)\d\d)[-_ .]?(?:0[1-9]|1[0-2])[-_ .]?(?:0[1-9]|[12]\d|3[01])(?!\d)")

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


def project_files(paths: list[str]) -> set[str]:
    """Every file in or below a folder that holds a code project."""
    roots = set()
    for path in paths:
        parts = path.split("/")
        if ".git" in parts[:-1]:
            roots.add("/".join(parts[:parts.index(".git")]))
        elif parts[-1].casefold() in _PROJECT_FILES or parts[-1].casefold().endswith(_PROJECT_SUFFIXES):
            roots.add("/".join(parts[:-1]))
    # An empty root means the selected folder itself is the project.
    prefixes = tuple(f"{root}/" for root in roots if root)
    return {path for path in paths if "" in roots or path.startswith(prefixes)}


def in_duplicates_folder(relative_path: str) -> bool:
    parts = relative_path.split("/")
    return len(parts) > 1 and parts[0].casefold() == DUPLICATES_FOLDER.casefold()


def _year_of(record: dict) -> str:
    """The year written in the file name, otherwise the year it was last changed."""
    in_name = _DATE_IN_NAME.search(record["relative_path"].rsplit("/", 1)[-1])
    if in_name:
        return in_name.group(1)
    modified = record.get("modified_at", "")[:4]
    return modified if modified.isdigit() else ""


def _type_and_year(folders: list[str], category: str, record: dict) -> list[str]:
    """Place a file under Category/Year, keeping its subfolders."""
    if folders and folders[0].casefold() == category.casefold():
        first, rest = folders[0], folders[1:]
    else:
        first, rest = category, folders
    if rest and re.fullmatch(r"(19|20)\d\d", rest[0]):
        return [first, *rest]
    year = _year_of(record)
    return [first, *([year] if year else []), *rest]


def _keep_rank(path: str, sort_by_type: bool) -> tuple:
    """Lowest wins: the copy that looks most like the original stays."""
    parts = path.split("/")
    name = Path(parts[-1])
    category = category_for_extension(name.suffix) or ""
    looks_copied = bool(re.search(r"\bcopy\b|\(\d+\)$", name.stem.replace("_", " ").casefold()))
    already_sorted = len(parts) > 1 and parts[0].casefold() == category.casefold()
    return (in_duplicates_folder(path), looks_copied, not (sort_by_type and already_sorted),
            len(parts), len(parts[-1]), path.casefold())


def _extra_copies(paths: set[str], groups, sort_by_type: bool, protected) -> dict[str, str]:
    """Map each duplicate that can safely be set aside to the copy being kept."""
    extras: dict[str, str] = {}
    for group in groups:
        members = [path for path in group["files"] if path in paths]
        # Empty files are all "identical" but are usually placeholders.
        if len(members) < 2 or not group["size_bytes"]:
            continue
        kept = min(members, key=lambda path: (path not in protected, _keep_rank(path, sort_by_type)))
        for path in members:
            category = category_for_extension(Path(path).suffix)
            if (path != kept and path not in protected and category in TIDY_CATEGORIES
                    and not in_duplicates_folder(path)):
                extras[path] = kept
    return extras


def build_taxonomy_plan(root_folder: str, files: list[dict], cancel_event: Event | None = None, *,
                        sort_by_type: bool = True, duplicate_groups=(),
                        suggestions: dict[str, str] | None = None,
                        protected=frozenset()) -> dict:
    """Plan moves and renames without altering files.

    Fixed rules decide duplicates and, with Taxonomy on, folders. AI suggestions
    (source -> destination) supply names, and folders only when Taxonomy is off.
    Protected (project) files and code files are never moved or renamed.
    """
    root = Path(root_folder).resolve()
    suggestions = suggestions or {}
    moves: list[dict] = []
    conflicts: list[dict] = []
    uncategorized: list[str] = []
    category_counts: dict[str, int] = {}
    paths = {record["relative_path"] for record in files}
    extras = _extra_copies(paths, duplicate_groups, sort_by_type, protected)
    taken = {path.casefold() for path in paths}

    for record in sorted(files, key=lambda item: (item["relative_path"].casefold(), item["relative_path"])):
        raise_if_cancelled(cancel_event)
        source_rel = record["relative_path"]
        category = category_for_extension(record.get("extension", ""))
        if category is None:
            uncategorized.append(source_rel)
        else:
            category_counts[category] = category_counts.get(category, 0) + 1
        # Files already set aside, and anything a program may depend on, stay put.
        if in_duplicates_folder(source_rel) or source_rel in protected or category == CODE_CATEGORY:
            continue

        *folders, name = source_rel.split("/")
        suggested = suggestions.get(source_rel) if category in TIDY_CATEGORIES else None
        suggested_folders = None
        if suggested:
            *suggested_folders, name = suggested.split("/")
        elif category in TIDY_CATEGORIES:
            name = clean_name(name)
        if source_rel in extras:
            folders = [DUPLICATES_FOLDER, *([category] if sort_by_type else [])]
            reason = f"Same content as {extras[source_rel]}."
        elif sort_by_type and category:
            sorted_folders = _type_and_year(folders, category, record)
            reason = (f"Group under {category} by year." if sorted_folders != folders
                      else "Tidier file name.")
            folders = sorted_folders
        else:
            reason = "Tidier file name."
            if suggested_folders is not None:
                folders = suggested_folders
        destination_rel = "/".join([*folders, name])
        if destination_rel == source_rel:
            continue

        def unavailable(candidate: str) -> bool:
            # A change of capitals only is the file itself, not a clash.
            if candidate.casefold() == source_rel.casefold():
                return False
            return candidate.casefold() in taken or (root / candidate).exists()

        stem, suffix = Path(name).stem, Path(name).suffix
        number = 2
        while unavailable(destination_rel):
            destination_rel = "/".join([*folders, f"{stem} ({number}){suffix}"])
            number += 1

        entry = {"source": source_rel, "destination": destination_rel,
                 "category": category or "(none)", "reason": reason}
        destination = (root / destination_rel).resolve()
        if root not in (root / source_rel).resolve().parents or root not in destination.parents:
            conflicts.append({**entry, "reason": "The proposed path is outside the selected folder."})
            continue
        if any(parent.is_file() for parent in destination.parents if root in parent.parents):
            conflicts.append({**entry, "reason": "A file already occupies the proposed destination folder path."})
            continue
        taken.add(destination_rel.casefold())
        moves.append(entry)

    raise_if_cancelled(cancel_event)
    return {
        "moves": moves,
        "duplicate_moves": [move for move in moves if move["source"] in extras],
        "conflicts": conflicts,
        "uncategorized": uncategorized,
        "category_counts": dict(sorted(category_counts.items(), key=lambda pair: pair[0].casefold())),
        "categorized_file_count": sum(category_counts.values()),
        "move_count": len(moves),
        "conflict_count": len(conflicts),
        "uncategorized_count": len(uncategorized),
    }
