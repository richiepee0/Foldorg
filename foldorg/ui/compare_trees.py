"""Before and after folder trees: tick what should move under Before, preview it under After."""
from __future__ import annotations

from pathlib import Path, PurePosixPath

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem

from foldorg.ui.theme import LARGE_FILE_COLOR


def _order(path: str) -> list:
    # Folders sort ahead of files at every level.
    parts = path.split("/")
    return [(index == len(parts) - 1, part.casefold()) for index, part in enumerate(parts)]


def after_structure(paths: list[str], moves: list[dict]) -> list[str]:
    """Every file's location once the moves are applied; emptied folders disappear."""
    moved = {move["source"]: move["destination"] for move in moves}
    return sorted((moved.get(path, path) for path in paths), key=_order)


def _bold(item: QTreeWidgetItem) -> None:
    font = item.font(0)
    font.setBold(True)
    item.setFont(0, font)


def _mark_large(item: QTreeWidgetItem) -> None:
    item.setForeground(0, QColor(LARGE_FILE_COLOR))


class FolderTree(QTreeWidget):
    def __init__(self, title: str):
        super().__init__()
        self.setHeaderLabel(title)
        self.setUniformRowHeights(True)

    def fill(self, root: str, paths: list[str]):
        """Build the tree top-down and return (file items, folder items) keyed by path."""
        self.clear()
        folders = {".": QTreeWidgetItem(self, [f"📁 {Path(root).name}"])}

        def folder(path: PurePosixPath) -> QTreeWidgetItem:
            # Windows treats "images" and "Images" as the same folder.
            key = path.as_posix().casefold()
            if key not in folders:
                folders[key] = QTreeWidgetItem(folder(path.parent), [f"📁 {path.name}"])
            return folders[key]

        files = {}
        for value in paths:
            path = PurePosixPath(value)
            files[value] = QTreeWidgetItem(folder(path.parent), [path.name])
        self.expandAll()
        return files, folders


class AfterTree(FolderTree):
    def __init__(self):
        super().__init__("After (proposed)")

    def load(self, root: str, paths: list[str], moves: list[dict], large=frozenset()) -> None:
        files, folders = self.fill(root, after_structure(paths, moves))
        moved = {move["source"]: move["destination"] for move in moves}
        for path in large:
            _mark_large(files[moved.get(path, path)])
        for move in moves:
            item = files[move["destination"]]
            item.setToolTip(0, f'Was: {move["source"]}')
            _bold(item)
        for key, item in folders.items():
            if key != "." and not (Path(root) / key).is_dir():
                item.setText(0, item.text(0) + "  (new)")
                _bold(item)


class BeforeTree(FolderTree):
    selection_changed = Signal()

    def __init__(self):
        super().__init__("Before (current)")
        self._leaves: list[tuple[QTreeWidgetItem, dict]] = []
        self._folders: dict[str, tuple[QTreeWidgetItem, list[QTreeWidgetItem]]] = {}
        # Ticking a folder changes many items; refresh once afterwards.
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.timeout.connect(self._refresh)
        self.itemChanged.connect(self._on_item_changed)

    def load(self, root: str, paths: list[str], moves: list[dict], large=frozenset()) -> None:
        self.blockSignals(True)
        self._leaves, self._folders = [], {}
        files, folders = self.fill(root, sorted(paths, key=_order))
        for path in large:
            _mark_large(files[path])
        for move in moves:
            item = files[move["source"]]
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(0, Qt.Checked)
            tip = f'Moves to: {move["destination"]}'
            item.setToolTip(0, f'{tip}\n{move["reason"]}' if move.get("reason") else tip)
            self._leaves.append((item, move))
            for parent in PurePosixPath(move["source"]).parents:
                key = parent.as_posix().casefold()
                if key not in self._folders:
                    node = folders[key]
                    node.setFlags(node.flags() | Qt.ItemIsUserCheckable)
                    node.setCheckState(0, Qt.Checked)
                    node.setData(0, Qt.UserRole, key)
                    self._folders[key] = (node, [])
                self._folders[key][1].append(item)
        self.blockSignals(False)
        self.selection_changed.emit()

    def selected_moves(self) -> list[dict]:
        return [move for item, move in self._leaves if item.checkState(0) == Qt.Checked]

    def set_folder_checked(self, key: str, checked: bool) -> None:
        self._folders[key.casefold()][0].setCheckState(0, Qt.Checked if checked else Qt.Unchecked)

    def _on_item_changed(self, item: QTreeWidgetItem, column: int) -> None:
        key = item.data(0, Qt.UserRole)
        if key and item.checkState(0) != Qt.PartiallyChecked:
            self.blockSignals(True)
            for leaf in self._folders[key][1]:
                leaf.setCheckState(0, item.checkState(0))
            self.blockSignals(False)
        self._refresh_timer.start(0)

    def _refresh(self) -> None:
        self.blockSignals(True)
        for node, leaves in self._folders.values():
            states = {leaf.checkState(0) for leaf in leaves}
            node.setCheckState(0, states.pop() if len(states) == 1 else Qt.PartiallyChecked)
        self.blockSignals(False)
        self.selection_changed.emit()
