from __future__ import annotations

from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView,
    QProgressBar, QTabWidget, QMessageBox, QFrame, QGridLayout,
    QAbstractItemView, QDialog,
)

from foldorg.core.scanner import scan_folder
from foldorg.core.scan_cancellation import ScanCancelled
from foldorg.core.duplicate_detector import detect_duplicates
from foldorg.core.taxonomy import build_taxonomy_plan
from foldorg.core.settings_store import SettingsStore
from foldorg.core.file_operations import (
    apply_moves, undo_moves, save_undo_state, load_undo_state, clear_undo_state,
)
from foldorg.ui.settings_dialog import SettingsDialog
from foldorg.ui.review_dialog import ReviewDialog


def format_size(byte_count: int) -> str:
    value = float(byte_count)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{int(value):,} B" if unit == "B" else f"{value:,.1f} {unit}"
        value /= 1024
    return f"{byte_count:,} B"


class ScanWorker(QObject):
    progress = Signal(str)
    completed = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, folder: str, settings: dict):
        super().__init__()
        self.folder = folder
        self.settings = settings
        self.cancel_event = Event()

    def request_cancel(self):
        self.cancel_event.set()

    def run(self):
        try:
            inventory = scan_folder(
                self.folder, self.progress.emit, cancel_event=self.cancel_event
            )
            results = {
                "inventory": inventory,
                "duplicates": None,
                "taxonomy": None,
                "settings": self.settings,
            }
            if self.settings.get("duplicate_detection"):
                results["duplicates"] = detect_duplicates(
                    self.folder, inventory["files"], self.progress.emit,
                    cancel_event=self.cancel_event,
                )
            if self.settings.get("taxonomy"):
                if self.cancel_event.is_set():
                    raise ScanCancelled("Scan cancelled by user.")
                self.progress.emit("Applying deterministic file-type taxonomy…")
                results["taxonomy"] = build_taxonomy_plan(self.folder, inventory["files"], cancel_event=self.cancel_event)
            if self.cancel_event.is_set():
                raise ScanCancelled("Scan cancelled by user.")
            self.progress.emit("Preparing scan results…")
            self.completed.emit(results)
        except ScanCancelled:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))


class MetricCard(QFrame):
    def __init__(self, label: str, value: str = "—"):
        super().__init__()
        self.setObjectName("metricCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 13, 16, 13)
        layout.setSpacing(3)
        self.value_label = QLabel(value)
        self.value_label.setObjectName("metricValue")
        label_widget = QLabel(label)
        label_widget.setObjectName("mutedText")
        layout.addWidget(self.value_label)
        layout.addWidget(label_widget)

    def set_value(self, value: str):
        self.value_label.setText(value)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Foldorg — Organize More. Stress Less.")
        # Start as a regular, centered desktop window rather than filling most
        # of the display. The standard Windows title bar keeps maximize enabled.
        self.resize(1100, 720)
        self.setMinimumSize(900, 620)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            frame = self.frameGeometry()
            frame.moveCenter(available.center())
            self.move(frame.topLeft())

        self.store = SettingsStore()
        self.settings = self.store.load()
        self.current_folder: str | None = None
        self.latest_results: dict | None = None
        self.scan_thread: QThread | None = None
        self.scan_worker: ScanWorker | None = None
        self.undo_state = load_undo_state(str(self.store.undo_path))

        self._build_ui()
        self._load_styles()
        self._refresh_undo_button()
        self._set_empty_state()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(28, 22, 28, 22)
        outer.setSpacing(16)

        header = QHBoxLayout()
        brand_column = QVBoxLayout()
        brand = QLabel("Foldorg")
        brand.setObjectName("brandTitle")
        tagline = QLabel("Organize More. Stress Less.")
        tagline.setObjectName("brandTagline")
        brand_column.addWidget(brand)
        brand_column.addWidget(tagline)
        header.addLayout(brand_column)
        header.addStretch()

        self.undo_button = QPushButton("Undo last apply")
        self.undo_button.setObjectName("secondaryButton")
        self.undo_button.clicked.connect(self.undo_last_apply)
        self.settings_button = QPushButton("Settings")
        self.settings_button.setObjectName("secondaryButton")
        self.settings_button.clicked.connect(self.open_settings)
        header.addWidget(self.undo_button)
        header.addWidget(self.settings_button)
        outer.addLayout(header)

        folder_frame = QFrame()
        folder_frame.setObjectName("folderCard")
        folder_layout = QVBoxLayout(folder_frame)
        folder_layout.setContentsMargins(18, 16, 18, 16)
        folder_layout.setSpacing(10)
        folder_top = QHBoxLayout()
        folder_label = QLabel("Selected folder")
        folder_label.setObjectName("sectionTitle")
        self.scan_status = QLabel("Choose a folder to begin")
        self.scan_status.setObjectName("statusPill")
        folder_top.addWidget(folder_label)
        folder_top.addStretch()
        folder_top.addWidget(self.scan_status)
        folder_layout.addLayout(folder_top)

        folder_row = QHBoxLayout()
        self.folder_path = QLineEdit()
        self.folder_path.setReadOnly(True)
        self.folder_path.setPlaceholderText("Browse to choose a folder…")
        self.browse_button = QPushButton("Browse")
        self.browse_button.clicked.connect(self.choose_folder)
        self.cancel_scan_button = QPushButton("Cancel scan")
        self.cancel_scan_button.setObjectName("secondaryButton")
        self.cancel_scan_button.clicked.connect(self.cancel_scan)
        self.cancel_scan_button.hide()
        folder_row.addWidget(self.folder_path, 1)
        folder_row.addWidget(self.browse_button)
        folder_row.addWidget(self.cancel_scan_button)
        folder_layout.addLayout(folder_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.hide()
        folder_layout.addWidget(self.progress_bar)
        self.progress_label = QLabel("")
        self.progress_label.setObjectName("mutedText")
        self.progress_label.hide()
        folder_layout.addWidget(self.progress_label)
        outer.addWidget(folder_frame)

        metrics = QGridLayout()
        metrics.setHorizontalSpacing(12)
        self.files_card = MetricCard("Files found")
        self.folders_card = MetricCard("Folders found")
        self.size_card = MetricCard("Total size")
        self.duplicates_card = MetricCard("Duplicate groups")
        metrics.addWidget(self.files_card, 0, 0)
        metrics.addWidget(self.folders_card, 0, 1)
        metrics.addWidget(self.size_card, 0, 2)
        metrics.addWidget(self.duplicates_card, 0, 3)
        outer.addLayout(metrics)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.overview_page = self._build_overview_page()
        self.files_page = self._build_files_page()
        self.tabs.addTab(self.overview_page, "Overview")
        self.tabs.addTab(self.files_page, "Files")
        outer.addWidget(self.tabs, 1)


    def _build_overview_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(10, 18, 10, 10)
        layout.setSpacing(12)
        self.overview_title = QLabel("Welcome to Foldorg")
        self.overview_title.setObjectName("pageTitle")
        self.overview_text = QLabel("Choose a folder to scan.")
        self.overview_text.setObjectName("mutedText")
        self.overview_text.setWordWrap(True)
        layout.addWidget(self.overview_title)
        layout.addWidget(self.overview_text)
        layout.addStretch()
        return page

    def _build_files_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(6, 12, 6, 6)
        self.files_table = QTableWidget(0, 6)
        self.files_table.setHorizontalHeaderLabels(["Name", "Type", "Size", "Created", "Modified", "Location"])
        self._configure_table(self.files_table)
        for column in range(5):
            self.files_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeToContents)
        self.files_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        layout.addWidget(self.files_table)
        return page

    @staticmethod
    def _configure_table(table):
        table.setAlternatingRowColors(True)
        table.setWordWrap(False)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.setSortingEnabled(False)

    def _load_styles(self):
        style_path = Path(__file__).resolve().parents[2] / "resources" / "styles.qss"
        try:
            self.setStyleSheet(style_path.read_text(encoding="utf-8"))
        except OSError:
            pass

    def _set_empty_state(self):
        self.files_card.set_value("—")
        self.folders_card.set_value("—")
        self.size_card.set_value("—")
        self.duplicates_card.set_value("—")
        self.scan_status.setText("Ready")
        self.overview_title.setText("Welcome to Foldorg")
        self.overview_text.setText("Choose a folder. Foldorg scans it automatically.")

    def choose_folder(self):
        selected = QFileDialog.getExistingDirectory(
            self, "Select a folder to scan", self.current_folder or str(Path.home())
        )
        if not selected:
            return
        self.current_folder = str(Path(selected).resolve())
        self.folder_path.setText(self.current_folder)
        self.start_scan()

    def start_scan(self):
        if not self.current_folder:
            return
        if self.scan_thread is not None:
            return

        self.latest_results = None
        self.browse_button.setEnabled(False)
        self.settings_button.setEnabled(False)
        self.scan_status.setText("Scanning…")
        self.progress_bar.show()
        self.cancel_scan_button.setEnabled(True)
        self.cancel_scan_button.show()
        self.progress_label.setText("Starting scan…")
        self.progress_label.show()
        self.overview_title.setText("Scanning your folder")
        self.overview_text.setText("Scanning files…")
        self.duplicates_card.set_value("…")

        thread = QThread(self)
        worker = ScanWorker(self.current_folder, self.settings.copy())
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(self._on_scan_progress)
        worker.completed.connect(self._on_scan_completed)
        worker.failed.connect(self._on_scan_failed)
        worker.cancelled.connect(self._on_scan_cancelled)
        worker.completed.connect(thread.quit)
        worker.failed.connect(thread.quit)
        worker.cancelled.connect(thread.quit)
        worker.completed.connect(worker.deleteLater)
        worker.failed.connect(worker.deleteLater)
        worker.cancelled.connect(worker.deleteLater)
        thread.finished.connect(self._on_scan_thread_finished)
        thread.finished.connect(thread.deleteLater)

        self.scan_thread = thread
        self.scan_worker = worker
        thread.start()

    def cancel_scan(self):
        if self.scan_worker is None:
            return
        self.cancel_scan_button.setEnabled(False)
        self.scan_status.setText("Cancelling…")
        self.progress_label.setText("Cancelling scan…")
        self.scan_worker.request_cancel()

    def _on_scan_progress(self, message: str):
        self.progress_label.setText(message)

    def _on_scan_cancelled(self):
        self.latest_results = None
        self.scan_status.setText("Scan cancelled")
        self.overview_title.setText("Scan cancelled")
        self.overview_text.setText("No changes were made. Select a folder to scan again.")
        self.files_table.setRowCount(0)
        self.files_card.set_value("—")
        self.folders_card.set_value("—")
        self.size_card.set_value("—")
        self.duplicates_card.set_value("—")
        self._rebuild_analysis_tabs({"duplicates": None, "taxonomy": None})
        self.tabs.setCurrentIndex(0)

    def _on_scan_thread_finished(self):
        self.scan_thread = None
        self.scan_worker = None
        self.browse_button.setEnabled(True)
        self.settings_button.setEnabled(True)
        self.progress_bar.hide()
        self.progress_label.hide()
        self.cancel_scan_button.hide()
        self.cancel_scan_button.setEnabled(True)

    def _on_scan_failed(self, message: str):
        self.scan_status.setText("Scan failed")
        self.overview_title.setText("Unable to scan this folder")
        self.overview_text.setText(message)
        self.duplicates_card.set_value("—")
        QMessageBox.critical(self, "Foldorg scan error", message)

    def _on_scan_completed(self, results: dict):
        self.latest_results = results
        inventory = results["inventory"]
        duplicates = results.get("duplicates")
        taxonomy = results.get("taxonomy")

        self.scan_status.setText("Scan complete")
        self.files_card.set_value(f'{inventory["file_count"]:,}')
        self.folders_card.set_value(f'{inventory["folder_count"]:,}')
        self.size_card.set_value(format_size(inventory["total_bytes"]))
        self.duplicates_card.set_value(
            f'{duplicates["duplicate_group_count"]:,}' if duplicates is not None else "Off"
        )
        self._populate_files(inventory["files"])
        self._rebuild_analysis_tabs(results)

        self.overview_title.setText("Scan complete")
        summary_parts = []
        if duplicates is not None:
            group_count = duplicates["duplicate_group_count"]
            summary_parts.append(
                f"{group_count} duplicate group{'s' if group_count != 1 else ''}"
            )
        if taxonomy is not None:
            move_count = taxonomy["move_count"]
            summary_parts.append(
                f"{move_count} taxonomy suggestion{'s' if move_count != 1 else ''}"
            )
        self.overview_text.setText(" · ".join(summary_parts) if summary_parts else "File inventory ready.")
        self.tabs.setCurrentIndex(0)

    def _populate_files(self, files: list[dict]):
        self.files_table.setSortingEnabled(False)
        self.files_table.setRowCount(len(files))
        for row, record in enumerate(files):
            values = [
                record["name"], record["file_type"], format_size(record["size_bytes"]),
                record["created_at"], record["modified_at"], record["relative_path"],
            ]
            for column, value in enumerate(values):
                self.files_table.setItem(row, column, QTableWidgetItem(str(value)))
        self.files_table.setSortingEnabled(True)

    def _rebuild_analysis_tabs(self, results: dict):
        while self.tabs.count() > 2:
            widget = self.tabs.widget(2)
            self.tabs.removeTab(2)
            widget.deleteLater()
        if results.get("duplicates") is not None:
            self.tabs.addTab(self._build_duplicates_page(results["duplicates"]), "Duplicates")
        if results.get("taxonomy") is not None:
            self.tabs.addTab(self._build_taxonomy_page(results["taxonomy"]), "Taxonomy")

    def _build_duplicates_page(self, result: dict):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(6, 12, 6, 6)
        intro = QLabel(
            f'{result["duplicate_group_count"]} groups · '
            f'{result["duplicate_file_count"]} matching files'
        )
        intro.setObjectName("mutedText")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["Group", "File", "Size", "Location"])
        self._configure_table(table)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        rows = [(group, relative_path) for group in result["groups"] for relative_path in group["files"]]
        table.setRowCount(len(rows))
        for row, (group, relative_path) in enumerate(rows):
            values = [group["group_id"], Path(relative_path).name, format_size(group["size_bytes"]), relative_path]
            for column, value in enumerate(values):
                table.setItem(row, column, QTableWidgetItem(str(value)))
        layout.addWidget(table, 1)
        if result["hash_errors"]:
            warning = QLabel(
                f'{len(result["hash_errors"])} candidate file(s) could not be hashed because '
                "they were inaccessible or changed during scanning."
            )
            warning.setObjectName("warningText")
            warning.setWordWrap(True)
            layout.addWidget(warning)
        return page

    def _build_taxonomy_page(self, result: dict):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(6, 12, 6, 6)
        intro = QLabel(
            f'{result["move_count"]} moves ready · '
            f'{result["conflict_count"]} conflicts · '
            f'{result["uncategorized_count"]} uncategorized'
        )
        intro.setObjectName("mutedText")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["Current location", "Category", "Suggested destination", "Status"])
        self._configure_table(table)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        rows = [(item, "Ready to review") for item in result["moves"]]
        rows.extend((item, "Conflict — not proposed") for item in result["conflicts"])
        table.setRowCount(len(rows))
        for row, (item, status) in enumerate(rows):
            values = [item["source"], item["category"], item["destination"], status]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if status.startswith("Conflict"):
                    cell.setToolTip(item["reason"])
                table.setItem(row, column, cell)
        layout.addWidget(table, 1)

        if result["uncategorized"]:
            unknown_label = QLabel(f'{len(result["uncategorized"])} files have unrecognized extensions.')
            unknown_label.setObjectName("mutedText")
            layout.addWidget(unknown_label)
        if result["conflicts"]:
            conflict_label = QLabel(f'{len(result["conflicts"])} moves skipped due to conflicts.')
            conflict_label.setObjectName("warningText")
            conflict_label.setWordWrap(True)
            layout.addWidget(conflict_label)

        actions = QHBoxLayout()
        actions.addStretch()
        review_button = QPushButton("Review & Apply")
        review_button.setEnabled(bool(result["moves"]))
        review_button.clicked.connect(lambda: self.review_taxonomy(result))
        actions.addWidget(review_button)
        layout.addLayout(actions)
        return page

    def review_taxonomy(self, taxonomy_result: dict):
        dialog = ReviewDialog(taxonomy_result, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        selected = dialog.selected_operations()
        answer = QMessageBox.question(
            self,
            "Confirm approved file moves",
            f"Foldorg is about to move {len(selected)} file(s) inside the selected folder.\n\n"
            "No files will be deleted. Continue?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            journal = apply_moves(self.current_folder, selected)
            save_undo_state(str(self.store.undo_path), self.current_folder, journal)
            self.undo_state = {"root": str(Path(self.current_folder).resolve()), "journal": journal}
            self._refresh_undo_button()
            QMessageBox.information(
                self, "Foldorg",
                f"Successfully applied {len(journal)} approved move(s). Foldorg will refresh the scan results now.",
            )
            self.start_scan()
        except Exception as exc:
            QMessageBox.critical(self, "Could not apply changes", str(exc))

    def undo_last_apply(self):
        state = self.undo_state or load_undo_state(str(self.store.undo_path))
        if not state:
            QMessageBox.information(self, "Nothing to undo", "There is no saved Foldorg move batch to undo.")
            self._refresh_undo_button()
            return
        root = state.get("root")
        journal = state.get("journal", [])
        answer = QMessageBox.question(
            self,
            "Undo last apply",
            f"Reverse the last Foldorg batch of {len(journal)} move(s)?\n\n"
            f"Original folder: {root}\n\n"
            "Undo will not overwrite files that now occupy an original location.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            removed_directories = undo_moves(root, journal)
            clear_undo_state(str(self.store.undo_path))
            self.undo_state = None
            self._refresh_undo_button()
            message = "Files restored to their original locations."
            if removed_directories:
                message += f" Removed {len(removed_directories)} empty folder(s) created by Foldorg."
            elif not any(item.get("created_directories") for item in journal):
                message += (
                    " This undo record is from an older Foldorg version, so it does not identify "
                    "which empty category folders were created. You can remove those empty folders "
                    "manually once; future undos will clean up Foldorg-created empty folders."
                )
            QMessageBox.information(self, "Foldorg", message)
            if self.current_folder and Path(self.current_folder).resolve() == Path(root).resolve():
                self.start_scan()
        except Exception as exc:
            QMessageBox.critical(self, "Undo could not be completed", str(exc))

    def _refresh_undo_button(self):
        state = self.undo_state or load_undo_state(str(self.store.undo_path))
        enabled = bool(state and state.get("journal"))
        self.undo_button.setEnabled(enabled)
        if enabled:
            self.undo_button.setToolTip(
                f'Undo {len(state["journal"])} move(s) from {state.get("root", "the previous folder")}'
            )
        else:
            self.undo_button.setToolTip("No saved Foldorg move batch to undo.")

    def open_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        updated = dialog.values()
        if updated == self.settings:
            return
        self.settings = updated
        self.store.save(self.settings)
        if self.current_folder:
            self.start_scan()
        else:
            self._set_empty_state()
