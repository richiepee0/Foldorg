"""Build the data that may be sent to the AI service. Nothing here uses the network."""
from __future__ import annotations

import html
import re
import zipfile
from pathlib import Path

from pypdf import PdfReader

MAX_FOLDER_FILES = 5000
AI_MAX_FILES = 1000
AI_BATCH_SIZE = 200
EXCERPT_CHARS = 500
_READ_LIMIT = 200_000
_TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".tsv"}
_OFFICE_PARTS = {
    ".docx": r"word/document\.xml",
    ".pptx": r"ppt/slides/slide\d+\.xml",
    ".xlsx": r"xl/sharedStrings\.xml",
}
_SYSTEM_NAMES = {"desktop.ini", "thumbs.db"}


def eligible_files(files: list[dict]) -> list[dict]:
    """Leave out hidden, system, and Office lock files; moving them can break things."""
    return [
        record for record in files
        if not any(part.startswith(".") for part in Path(record["relative_path"]).parts)
        and not record["name"].startswith("~$")
        and record["name"].casefold() not in _SYSTEM_NAMES
    ]


def _office_text(path: Path, part_pattern: str) -> str:
    pieces: list[str] = []
    with zipfile.ZipFile(path) as archive:
        for name in sorted(n for n in archive.namelist() if re.fullmatch(part_pattern, n))[:3]:
            with archive.open(name) as member:
                xml = member.read(_READ_LIMIT).decode("utf-8", errors="ignore")
            xml = re.sub(r"</(w:p|a:p|si)>", " ", xml)
            pieces.append(html.unescape(re.sub(r"<[^>]*>", "", xml)))
    return " ".join(pieces)


def extract_excerpt(path: Path, extension: str) -> str:
    """Return the start of a document's text, or an empty string if it cannot be read."""
    try:
        if extension in _TEXT_EXTENSIONS:
            with path.open("rb") as handle:
                text = handle.read(EXCERPT_CHARS * 4).decode("utf-8-sig", errors="ignore")
        elif extension in _OFFICE_PARTS:
            text = _office_text(path, _OFFICE_PARTS[extension])
        elif extension == ".pdf":
            text = " ".join(page.extract_text() or "" for page in PdfReader(path).pages[:2])
        else:
            return ""
    except Exception:  # damaged or encrypted documents raise many different errors
        return ""
    return " ".join(text.split())[:EXCERPT_CHARS]


def build_payload(root_folder: str, files: list[dict], include_excerpts: bool) -> dict:
    """Only the folder's own name is included, never its full path."""
    root = Path(root_folder).resolve()
    entries = []
    for index, record in enumerate(eligible_files(files)):
        entry = {
            "id": index,
            "path": record["relative_path"],
            "size_bytes": record["size_bytes"],
            "modified": record["modified_at"],
        }
        if include_excerpts:
            path = (root / record["relative_path"]).resolve()
            if root in path.parents:
                excerpt = extract_excerpt(path, record["extension"])
                if excerpt:
                    entry["excerpt"] = excerpt
        entries.append(entry)
    return {"folder_name": root.name, "files": entries}
