from __future__ import annotations

import json

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout,
)

from foldorg.core.ai_payload import AI_MAX_FILES


def make_table(headers: list[str], stretch: tuple[int, ...]) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.setWordWrap(False)
    table.verticalHeader().setVisible(False)
    for column in range(len(headers)):
        mode = QHeaderView.Stretch if column in stretch else QHeaderView.ResizeToContents
        table.horizontalHeader().setSectionResizeMode(column, mode)
    return table


class ConfirmSendDialog(QDialog):
    """Ask before anything leaves the computer. Accepted with use_ai False means skip the AI."""

    def __init__(self, file_count: int, build_payload, model: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Use AI?")
        self.setMinimumWidth(520)
        self.build_payload = build_payload
        self.model = model
        self.payload: dict | None = None
        self.use_ai = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        heading = QLabel("Use AI to rename and organize?")
        heading.setObjectName("heading")
        notice = QLabel(f"Names, paths, sizes and dates of {file_count} files will be sent to OpenAI.")
        notice.setObjectName("muted")
        notice.setWordWrap(True)
        self.instructions = QLineEdit()
        self.instructions.setPlaceholderText("Optional: e.g. organize by project and year")
        self.excerpts = QCheckBox("Also send short text previews from documents")
        for widget in (heading, notice, self.instructions, self.excerpts):
            layout.addWidget(widget)

        buttons = QHBoxLayout()
        review = QPushButton("Review data")
        skip = QPushButton("Continue without AI")
        for button in (review, skip):
            button.setObjectName("secondary")
            button.setAutoDefault(False)
        use = QPushButton("Use AI")
        use.setDefault(True)
        review.clicked.connect(self._review)
        skip.clicked.connect(self.accept)
        use.clicked.connect(self._use_ai)
        buttons.addWidget(review)
        buttons.addStretch()
        buttons.addWidget(skip)
        buttons.addWidget(use)
        layout.addSpacing(6)
        layout.addLayout(buttons)

    def _use_ai(self):
        self.use_ai = True
        self.accept()

    def _review(self):
        payload = self.build_payload(self.excerpts.isChecked())
        dialog = SendPreviewDialog(payload, self.instructions.text().strip(), self.model, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.payload = dialog.selected_payload()
            self._use_ai()


class SendPreviewDialog(QDialog):
    """Show exactly what would leave the computer and let the user exclude files."""

    def __init__(self, payload: dict, instructions: str, model: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Data to be sent")
        self.resize(900, 600)
        self.payload = payload
        self.instructions = instructions

        layout = QVBoxLayout(self)
        intro = QLabel(f"Model: {model}. Untick anything confidential.")
        intro.setObjectName("muted")
        layout.addWidget(intro)

        self.table = make_table(["Send", "File", "Text preview"], (1, 2))
        self.table.setRowCount(len(payload["files"]))
        for row, entry in enumerate(payload["files"]):
            check = QTableWidgetItem()
            check.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            check.setCheckState(Qt.Checked if row < AI_MAX_FILES else Qt.Unchecked)
            self.table.setItem(row, 0, check)
            self.table.setItem(row, 1, QTableWidgetItem(entry["path"]))
            excerpt = QTableWidgetItem(entry.get("excerpt", ""))
            excerpt.setToolTip(entry.get("excerpt", ""))
            self.table.setItem(row, 2, excerpt)
        layout.addWidget(self.table, 2)

        layout.addWidget(QLabel("Exact data"))
        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        layout.addWidget(self.raw, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Send to OpenAI")
        buttons.accepted.connect(self._accept_if_valid)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.table.itemChanged.connect(self._refresh_raw)
        self._refresh_raw()

    def selected_payload(self) -> dict:
        files = [
            entry for row, entry in enumerate(self.payload["files"])
            if self.table.item(row, 0).checkState() == Qt.Checked
        ]
        return {**self.payload, "files": files}

    def _refresh_raw(self):
        data = {"user_instructions": self.instructions, **self.selected_payload()}
        self.raw.setPlainText(json.dumps(data, indent=2, ensure_ascii=False))

    def _accept_if_valid(self):
        if not 0 < len(self.selected_payload()["files"]) <= AI_MAX_FILES:
            QMessageBox.information(self, "Choose files", f"Select between 1 and {AI_MAX_FILES} files.")
            return
        self.accept()
