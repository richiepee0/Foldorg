"""A small legend that splits a new file name into title, detail and file type."""
from __future__ import annotations

from pathlib import PurePosixPath

from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget


def name_parts(moves: list[dict]) -> tuple[str, str, str] | None:
    """Parts of the first proposed name written as "Title - Detail.ext"."""
    for move in moves:
        path = PurePosixPath(move["destination"])
        title, separator, detail = path.stem.rpartition(" - ")
        if separator and title and detail and path.suffix:
            return title, detail, path.suffix
    return None


class NameLegend(QWidget):
    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        intro = QLabel("How a new name reads:")
        intro.setObjectName("muted")
        layout.addWidget(intro)
        self.values: list[QLabel] = []
        for caption in ("title", "detail", "file type (unchanged)"):
            layout.addSpacing(10)
            value = QLabel()
            value.setObjectName("chip")
            label = QLabel(caption)
            label.setObjectName("muted")
            layout.addWidget(value)
            layout.addWidget(label)
            self.values.append(value)
        layout.addStretch()

    def show_example(self, moves: list[dict]) -> None:
        parts = name_parts(moves)
        self.setVisible(parts is not None)
        if parts:
            for label, text in zip(self.values, parts):
                label.setText(text if len(text) <= 28 else text[:27] + "…")
