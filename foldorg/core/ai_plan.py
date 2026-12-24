"""Turn an AI response into safe, reviewable moves. The response is treated as untrusted."""
from __future__ import annotations

from pathlib import Path

from foldorg.core.naming import valid_component

MAX_FOLDER_DEPTH = 3
MAX_PATH_LENGTH = 250


def _problem(root: Path, source: str, folders: list[str], name: str) -> str | None:
    if len(folders) > MAX_FOLDER_DEPTH or not all(valid_component(part) for part in folders):
        return "The proposed folder is not a safe Windows folder name."
    if not valid_component(name):
        return "The proposed file name is not a safe Windows file name."
    if Path(name).suffix.casefold() != Path(source).suffix.casefold():
        return "The file extension would change."
    destination = root.joinpath(*folders, name)
    if len(str(destination)) > MAX_PATH_LENGTH:
        return "The proposed path is too long for Windows."
    if root not in destination.resolve().parents:
        return "The proposed path is outside the selected folder."
    # A change of capitals only finds the file itself at the destination.
    if destination.exists() and destination.relative_to(root).as_posix().casefold() != source.casefold():
        return "A file or folder already exists there."
    if any(parent.is_file() for parent in destination.parents if root in parent.parents):
        return "A file occupies the proposed folder path."
    return None


def build_ai_plan(root_folder: str, payload: dict, response: dict) -> dict:
    root = Path(root_folder).resolve()
    sources = {entry["id"]: entry["path"] for entry in payload["files"]}
    moves: list[dict] = []
    conflicts: list[dict] = []
    seen_ids: set[int] = set()
    seen_destinations: set[str] = set()

    for item in response.get("files", []):
        file_id = item.get("id")
        # Only files that were actually sent can be changed.
        if file_id not in sources or file_id in seen_ids:
            continue
        seen_ids.add(file_id)
        source = sources[file_id]
        folder = str(item.get("folder", "")).replace("\\", "/").removesuffix("/")
        folders = folder.split("/") if folder else []
        name = str(item.get("name", ""))
        destination = "/".join([*folders, name])
        if destination == source:
            continue
        entry = {"source": source, "destination": destination,
                 "category": folder or "(top level)", "reason": str(item.get("reason", ""))}
        problem = _problem(root, source, folders, name)
        if problem is None and destination.casefold() in seen_destinations:
            problem = "Another file is proposed for the same destination."
        if problem:
            conflicts.append({**entry, "reason": problem})
        else:
            seen_destinations.add(destination.casefold())
            moves.append(entry)

    return {
        "naming_convention": str(response.get("naming_convention", "")),
        "moves": moves,
        "conflicts": conflicts,
    }
