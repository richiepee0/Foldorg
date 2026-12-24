"""Sizes tab: a pie chart of what takes up space, with large files in red."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QTableWidgetItem, QVBoxLayout, QWidget,
)

from foldorg.ui.ai_dialogs import make_table
from foldorg.ui.theme import LARGE_FILE_COLOR

TOP_FILES = 5
_LARGE_SHADES = [LARGE_FILE_COLOR, "#b4232a", "#ff8a8f", "#8f1d22"]
_NORMAL_SHADES = ["#8fbc8b", "#d8b48a", "#5b7f95", "#b7c9b9", "#6f9a7b"]
_OTHER_COLOR = "#9aa3a0"


def format_size(byte_count: int) -> str:
    value = float(byte_count)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{int(value):,} B" if unit == "B" else f"{value:,.1f} {unit}"
        value /= 1024
    return f"{byte_count:,} B"


def size_slices(files: list[dict], large_threshold: int) -> list[dict]:
    """Every large file, at least the biggest few, then everything else as one slice."""
    ordered = sorted(files, key=lambda item: (-item["size_bytes"], item["relative_path"].casefold()))
    large_count = sum(item["size_bytes"] >= large_threshold for item in ordered)
    shown = max(large_count, TOP_FILES)
    slices = [
        {"label": item["relative_path"], "size": item["size_bytes"],
         "large": item["size_bytes"] >= large_threshold}
        for item in ordered[:shown]
    ]
    rest = ordered[shown:]
    if rest:
        slices.append({"label": f"All other files ({len(rest)})",
                       "size": sum(item["size_bytes"] for item in rest), "large": False, "other": True})
    large_number = normal_number = 0
    for item in slices:
        if item.get("other"):
            item["color"] = _OTHER_COLOR
        elif item["large"]:
            item["color"] = _LARGE_SHADES[large_number % len(_LARGE_SHADES)]
            large_number += 1
        else:
            item["color"] = _NORMAL_SHADES[normal_number % len(_NORMAL_SHADES)]
            normal_number += 1
    return slices


class PieChart(QWidget):
    def __init__(self):
        super().__init__()
        self.slices: list[dict] = []
        self.setMinimumSize(240, 240)

    def paintEvent(self, event):
        total = sum(item["size"] for item in self.slices)
        if not total:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height()) - 12
        circle = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
        # A thin outline in the background color separates neighbouring slices.
        painter.setPen(QPen(self.palette().window().color(), 2))
        done = 0
        for item in self.slices:
            start = 90 * 16 - round(done / total * 360 * 16)
            done += item["size"]
            end = 90 * 16 - round(done / total * 360 * 16)
            painter.setBrush(QColor(item["color"]))
            if end - start <= -360 * 16:
                painter.drawEllipse(circle)
            else:
                painter.drawPie(circle, start, end - start)


class SizesPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        row = QHBoxLayout()
        self.chart = PieChart()
        self.table = make_table(["File", "Size", "Share of folder"], (0,))
        row.addWidget(self.chart, 2)
        row.addWidget(self.table, 3)
        layout.addLayout(row, 1)

    def load(self, files: list[dict], large: dict) -> None:
        slices = size_slices(files, large["threshold_bytes"])
        total = sum(item["size"] for item in slices) or 1
        count = large["large_file_count"]
        limit = format_size(large["threshold_bytes"])
        text = (f"{count} large file{'' if count == 1 else 's'} ({limit} or more), shown in red."
                if count else f"No large files ({limit} or more).")
        text += f" This folder's files total {format_size(sum(item['size'] for item in slices))}."
        if large["free_bytes"] is not None:
            text += f" Free space on this drive: {format_size(large['free_bytes'])}."
        if large["low_disk_space"]:
            text += " Low disk space can slow your computer."
        self.summary.setText(text)

        self.chart.slices = slices
        self.chart.update()
        self.table.setRowCount(len(slices))
        for row, item in enumerate(slices):
            name = QTableWidgetItem(item["label"])
            name.setData(Qt.DecorationRole, QColor(item["color"]))
            cells = [name, QTableWidgetItem(format_size(item["size"])),
                     QTableWidgetItem(f"{item['size'] / total:.0%}")]
            for column, cell in enumerate(cells):
                if item["large"]:
                    cell.setForeground(QColor(LARGE_FILE_COLOR))
                self.table.setItem(row, column, cell)
