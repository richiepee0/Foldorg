from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QHBoxLayout, QHeaderView, QMessageBox,
)


class ReviewDialog(QDialog):
    def __init__(self, taxonomy_result: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Review taxonomy changes")
        self.resize(980, 620)
        self._operations = taxonomy_result.get("moves", [])

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        title = QLabel("Review proposed file moves")
        title.setObjectName("dialogHeading")
        intro = QLabel(
            "Select the moves you approve. Foldorg will not overwrite existing files "
            "or automatically rename files to resolve conflicts."
        )
        intro.setObjectName("mutedText")
        intro.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(intro)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Approve", "Current location", "Category", "Proposed destination"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(True)
        self.table.setRowCount(len(self._operations))
        for row, operation in enumerate(self._operations):
            check = QTableWidgetItem()
            check.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            check.setCheckState(Qt.Checked)
            check.setData(Qt.UserRole, row)
            self.table.setItem(row, 0, check)
            self.table.setItem(row, 1, QTableWidgetItem(operation["source"]))
            self.table.setItem(row, 2, QTableWidgetItem(operation["category"]))
            self.table.setItem(row, 3, QTableWidgetItem(operation["destination"]))
        layout.addWidget(self.table, 1)

        conflicts = taxonomy_result.get("conflicts", [])
        if conflicts:
            conflict_label = QLabel(
                f"{len(conflicts)} conflict(s) will be skipped. Their reasons are shown "
                "as tooltips in the Taxonomy results."
            )
            conflict_label.setObjectName("warningText")
            conflict_label.setWordWrap(True)
            layout.addWidget(conflict_label)

        footer = QHBoxLayout()
        select_all = QPushButton("Select all")
        select_none = QPushButton("Select none")
        select_all.clicked.connect(lambda: self._set_all(Qt.Checked))
        select_none.clicked.connect(lambda: self._set_all(Qt.Unchecked))
        footer.addWidget(select_all)
        footer.addWidget(select_none)
        footer.addStretch()
        layout.addLayout(footer)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Approve selected moves")
        buttons.accepted.connect(self._accept_if_any)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _set_all(self, state):
        for row in range(self.table.rowCount()):
            self.table.item(row, 0).setCheckState(state)

    def _accept_if_any(self):
        if not self.selected_operations():
            QMessageBox.information(self, "Nothing selected", "Select at least one move to approve.")
            return
        self.accept()

    def selected_operations(self) -> list[dict]:
        selected = []
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item and item.checkState() == Qt.Checked:
                selected.append(self._operations[item.data(Qt.UserRole)])
        return selected
