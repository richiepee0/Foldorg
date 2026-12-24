"""Rules for tidy and safe file names."""
from __future__ import annotations

import re
from pathlib import Path

# Code, installers, fonts and unknown types are often referenced by name, so renaming
# or setting them aside could break something.
TIDY_CATEGORIES = {
    "Documents", "Spreadsheets", "Presentations", "PDFs", "Images", "Audio", "Videos", "Archives",
}
_MINOR_WORDS = {"a", "an", "and", "as", "at", "by", "for", "in", "of", "on", "or", "the", "to", "with"}
_INVALID_CHARACTERS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL",
                   *(f"COM{n}" for n in range(1, 10)), *(f"LPT{n}" for n in range(1, 10))}


def valid_component(name: str) -> bool:
    return (
        0 < len(name) <= 150
        and not _INVALID_CHARACTERS.search(name)
        and not name.startswith((".", " ", "~$"))
        and not name.endswith((".", " "))
        and name.split(".")[0].strip().upper() not in _RESERVED_NAMES
    )


def _capitalize(word: str, first: bool) -> str:
    # Words that already contain capitals, such as "IMG" or "iPhone", are left alone.
    if not word.islower() or re.fullmatch(r"v\d+", word) or (not first and word in _MINOR_WORDS):
        return word
    return word[0].upper() + word[1:]


def clean_name(name: str) -> str:
    """Tidy a file name, e.g. "file_1.txt" -> "File 1.txt". The extension never changes."""
    suffix = Path(name).suffix
    stem = name[:len(name) - len(suffix)]
    if stem.startswith(("_", ".", "~")):
        return name
    text = re.sub(r"(?<=\d)_(?=\d)", "-", stem)  # keep dates readable: 2024_01_05
    words = re.sub(r"[_\s]+", " ", text).strip(" .-").split(" ")
    if not words[0]:
        return name
    cleaned = " ".join(_capitalize(word, index == 0) for index, word in enumerate(words)) + suffix
    return cleaned if valid_component(cleaned) else name
