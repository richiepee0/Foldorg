"""Four screens: home, loading, plan preview, and all done."""
from __future__ import annotations

import os
import threading
from datetime import datetime
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QListWidget,
    QMainWindow, QMessageBox, QProgressBar, QPushButton, QStackedWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget,
)

from foldorg.core.ai_client import request_key, request_plan_in_batches, reuse_or_request
from foldorg.core.ai_payload import AI_MAX_FILES, MAX_FOLDER_FILES, build_payload, eligible_files
from foldorg.core.ai_plan import build_ai_plan
from foldorg.core.api_key import delete_api_key, load_api_key, save_api_key
from foldorg.core.duplicate_detector import detect_duplicates
from foldorg.core.file_operations import (
    apply_moves, load_history, save_history, undo_moves,
)
from foldorg.core.large_files import find_large_files
from foldorg.core.scan_cancellation import raise_if_cancelled
from foldorg.core.scanner import scan_folder
from foldorg.core.settings_store import SettingsStore
from foldorg.core.taxonomy import (
    CODE_CATEGORY, DUPLICATES_FOLDER, build_taxonomy_plan, category_for_extension,
    in_duplicates_folder, project_files,
)
from foldorg.ui.ai_dialogs import ConfirmSendDialog, make_table
from foldorg.ui.compare_trees import AfterTree, BeforeTree
from foldorg.ui.name_legend import NameLegend
from foldorg.ui.settings_dialog import SettingsDialog
from foldorg.ui.sizes_tab import SizesPage
from foldorg.ui.theme import RESOURCES, apply_theme
from foldorg.ui.why_dialog import WhyDialog


def plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def analyze_folder(folder: str, settings: dict, report, cancel_event: Event) -> dict:
    report(10, "Reading file names…")
    inventory = scan_folder(folder, cancel_event=cancel_event, max_files=MAX_FOLDER_FILES)
    report(40, "Looking for duplicates… large folders can take a few minutes")
    duplicates = None
    if settings["duplicate_detection"]:
        duplicates = detect_duplicates(folder, inventory["files"], cancel_event=cancel_event)
    report(75, "Checking file sizes…")
    large_files = find_large_files(folder, inventory["files"])
    # Project detection needs hidden entries such as .git, so it uses the full inventory.
    projects = project_files([record["relative_path"] for record in inventory["files"]])
    code_safe = {
        record["relative_path"] for record in eligible_files(inventory["files"])
        if record["relative_path"] in projects
        or category_for_extension(record["extension"]) == CODE_CATEGORY
    }
    local_plan = build_taxonomy_plan(
        folder, eligible_files(inventory["files"]), cancel_event=cancel_event,
        sort_by_type=settings["taxonomy"],
        duplicate_groups=duplicates["groups"] if duplicates else (), protected=code_safe,
    )
    report(100, "Scan complete")
    return {"inventory": inventory, "duplicates": duplicates, "code_safe": code_safe,
            "large_files": large_files, "local_plan": local_plan}


class BackgroundTask(QObject):
    """Run work on a daemon thread and deliver the outcome on the UI thread."""
    progress = Signal(int, str)
    _finished = Signal(object, object)

    def __init__(self, parent, work, on_success, on_error, on_progress=None):
        super().__init__(parent)
        self.cancelled = False
        self.on_success, self.on_error, self.on_progress = on_success, on_error, on_progress
        self.progress.connect(self._report)
        self._finished.connect(self._deliver)
        threading.Thread(target=self._run, args=(work,), daemon=True).start()

    def _run(self, work):
        try:
            result, error = work(self.progress.emit), None
        except Exception as exc:
            result, error = None, exc
        self._finished.emit(result, error)

    @Slot(int, str)
    def _report(self, value: int, message: str):
        if self.on_progress and not self.cancelled:
            self.on_progress(value, message)

    @Slot(object, object)
    def _deliver(self, result, error):
        if not self.cancelled:
            if error is None:
                self.on_success(result)
            else:
                self.on_error(error)
        self.deleteLater()


def _button(text: str, on_click, name: str = "") -> QPushButton:
    button = QPushButton(text)
    button.setObjectName(name)
    button.setCursor(Qt.PointingHandCursor)
    button.clicked.connect(lambda: on_click())
    return button


def _label(text: str = "", name: str = "") -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setAlignment(Qt.AlignCenter)
    label.setWordWrap(True)
    return label


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Foldorg")
        self.resize(1040, 700)
        self.setMinimumSize(820, 580)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            frame = self.frameGeometry()
            frame.moveCenter(screen.availableGeometry().center())
            self.move(frame.topLeft())

        self.store = SettingsStore()
        self.settings = self.store.load()
        self.history = load_history(str(self.store.undo_path))
        self.folder: str | None = None
        self.results: dict | None = None
        self.moves: list[dict] = []
        self.task: BackgroundTask | None = None
        self.cancel_event = Event()
        self.moving = False

        apply_theme(self.settings["dark_theme"])
        self.stack = QStackedWidget()
        self.home_page = self._build_home()
        self.loading_page = self._build_loading()
        self.preview_page = self._build_preview()
        self.done_page = self._build_history()
        for page in (self.home_page, self.loading_page, self.preview_page, self.done_page):
            self.stack.addWidget(page)
        self.setCentralWidget(self.stack)
        self.show_home()

    # Screens

    def _logo(self, height: int) -> QLabel:
        label = QLabel()
        pixmap = QPixmap(str(RESOURCES / "logo.png"))
        if not pixmap.isNull():
            ratio = self.devicePixelRatioF()
            pixmap = pixmap.scaledToHeight(int(height * ratio), Qt.SmoothTransformation)
            pixmap.setDevicePixelRatio(ratio)
            label.setPixmap(pixmap)
        label.setAlignment(Qt.AlignCenter)
        return label

    def _build_home(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 18, 24, 18)

        top = QHBoxLayout()
        top.addStretch()
        self.dark_checkbox = QCheckBox("Dark theme")
        self.dark_checkbox.setChecked(self.settings["dark_theme"])
        self.dark_checkbox.toggled.connect(self.set_dark_theme)
        top.addWidget(self.dark_checkbox)
        top.addSpacing(12)
        top.addWidget(_button("Settings", self.open_settings, "secondary"))
        layout.addLayout(top)

        layout.addStretch(2)
        layout.addWidget(self._logo(130))
        layout.addWidget(_label("Foldorg", "title"))
        layout.addWidget(_label("Organize More. Stress Less.", "muted"))
        layout.addSpacing(26)
        layout.addWidget(_button("Browse folder", self.choose_folder, "large"), 0, Qt.AlignCenter)
        layout.addSpacing(10)
        layout.addWidget(_label(
            f"Up to {MAX_FOLDER_FILES:,} files at a time. For bigger folders, pick a subfolder.",
            "muted",
        ))
        layout.addStretch(3)
        return page

    def _build_loading(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(80, 24, 80, 24)
        layout.addStretch()
        layout.addWidget(self._logo(80))
        layout.addSpacing(16)
        self.loading_title = _label(name="heading")
        layout.addWidget(self.loading_title)
        layout.addSpacing(14)
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(12)
        layout.addWidget(self.progress_bar)
        self.loading_status = _label(name="muted")
        layout.addWidget(self.loading_status)
        layout.addSpacing(18)
        self.cancel_button = _button("Cancel", self.cancel, "secondary")
        layout.addWidget(self.cancel_button, 0, Qt.AlignCenter)
        layout.addStretch()
        return page

    def _build_preview(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(8)
        heading = QLabel("Your plan")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        self.plan_summary = QLabel()
        self.plan_summary.setObjectName("muted")
        self.plan_summary.setWordWrap(True)
        layout.addWidget(self.plan_summary)
        self.plan_note = QLabel()
        self.plan_note.setObjectName("warning")
        self.plan_note.setWordWrap(True)
        layout.addWidget(self.plan_note)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setDrawBase(False)
        self.tabs.tabBar().setExpanding(False)
        self.compare_page = QWidget()
        compare = QHBoxLayout(self.compare_page)
        compare.setContentsMargins(0, 6, 0, 0)
        compare.setSpacing(12)
        self.before_tree = BeforeTree()
        self.after_tree = AfterTree()
        self.before_tree.selection_changed.connect(self._on_selection_changed)
        compare.addWidget(self.before_tree)
        compare.addWidget(self.after_tree)
        self.duplicates_table = make_table(["Identical files", "Group", "Suggestion"], (0,))
        self.sizes_page = SizesPage()
        self.name_legend = NameLegend()
        layout.addWidget(self.name_legend)
        layout.addWidget(self.tabs, 1)
        hint = QLabel("Untick anything under Before that should stay as it is.")
        hint.setObjectName("muted")
        layout.addWidget(hint)

        actions = QHBoxLayout()
        actions.addWidget(_button("Start over", self.show_home, "secondary"))
        actions.addWidget(_button("Why?", self.show_why, "secondary"))
        actions.addStretch()
        self.taxonomy_button = _button("Turn on Taxonomy", self.turn_on_taxonomy)
        actions.addWidget(self.taxonomy_button)
        self.history_button = _button("Undo && History", self.open_history, "secondary")
        actions.addWidget(self.history_button)
        self.apply_button = _button("Apply Changes", self.apply_plan)
        actions.addWidget(self.apply_button)
        layout.addSpacing(6)
        layout.addLayout(actions)
        return page

    def _build_history(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(80, 24, 80, 24)
        layout.addStretch()
        layout.addWidget(self._logo(80))
        layout.addSpacing(12)
        self.done_title = _label(name="title")
        layout.addWidget(self.done_title)
        self.done_text = _label(name="muted")
        layout.addWidget(self.done_text)
        layout.addSpacing(12)
        self.history_list = QListWidget()
        self.history_list.setSelectionMode(QAbstractItemView.NoSelection)
        self.history_list.setFocusPolicy(Qt.NoFocus)
        self.history_list.setMaximumHeight(170)
        layout.addWidget(self.history_list)
        layout.addSpacing(18)
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.back_button = _button("Back to Review", self.back_to_review, "secondary")
        self.undo_last_button = _button("Undo Last Operation", self.undo, "secondary")
        self.undo_all_button = _button("Undo All", self.confirm_undo_all, "secondary")
        for button in (self.back_button, self.undo_last_button, self.undo_all_button):
            buttons.addWidget(button)
        buttons.addWidget(_button("Organize another folder", self.show_home))
        buttons.addStretch()
        layout.addLayout(buttons)
        layout.addStretch()
        return page

    # Home

    def show_home(self):
        self.stack.setCurrentWidget(self.home_page)

    def set_dark_theme(self, dark: bool):
        self.settings["dark_theme"] = dark
        self.store.save(self.settings)
        apply_theme(dark)

    def open_settings(self):
        try:
            has_api_key = bool(load_api_key())
        except Exception:
            has_api_key = False
        dialog = SettingsDialog(self.settings, self, has_api_key)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            if dialog.api_key.text().strip():
                save_api_key(dialog.api_key.text())
            elif dialog.remove_key.isChecked():
                delete_api_key()
        except Exception as exc:
            QMessageBox.critical(self, "API key not saved", str(exc))
        values = dialog.values()
        values["ai_model"] = values["ai_model"] or self.settings["ai_model"]
        self.settings.update(values)
        self.store.save(self.settings)

    def choose_folder(self):
        selected = QFileDialog.getExistingDirectory(
            self, "Select a folder to organize", self.folder or str(Path.home())
        )
        if selected:
            self.start_scan(selected)

    # Loading

    def _show_loading(self, title: str, message: str, busy: bool = False):
        self.loading_title.setText(title)
        self.loading_status.setText(message)
        # A range of 0–0 animates the bar while the waiting time is unknown.
        self.progress_bar.setRange(0, 0 if busy else 100)
        self.progress_bar.setValue(0)
        self.cancel_button.setVisible(True)
        self.stack.setCurrentWidget(self.loading_page)

    def _set_progress(self, value: int, message: str):
        self.progress_bar.setValue(value)
        self.loading_status.setText(message)

    def cancel(self):
        self.cancel_event.set()
        if self.task is not None:
            self.task.cancelled = True
        self.show_home()

    def start_scan(self, folder: str):
        self.folder = str(Path(folder).resolve())
        self.cancel_event = Event()
        self._show_loading(f"Scanning “{Path(self.folder).name}”", "Starting…")
        folder, settings, cancel_event = self.folder, dict(self.settings), self.cancel_event
        self.task = BackgroundTask(
            self,
            lambda report: analyze_folder(folder, settings, report, cancel_event),
            self._on_scanned,
            self._on_scan_failed,
            self._set_progress,
        )

    def _on_scan_failed(self, error: Exception):
        self.show_home()
        QMessageBox.warning(self, "Could not scan this folder", str(error))

    def _on_scanned(self, results: dict):
        self.results = results
        files = results["inventory"]["files"]
        local_plan = results["local_plan"]
        # Extra copies are handled locally, and code is never changed, so neither is sent.
        set_aside = {move["source"] for move in local_plan["duplicate_moves"]}
        code_safe = results["code_safe"]
        ai_files = eligible_files([
            record for record in files
            if record["relative_path"] not in set_aside | code_safe
            and not in_duplicates_folder(record["relative_path"])
        ])
        try:
            api_key = load_api_key()
        except Exception:
            api_key = None
        if not api_key or not ai_files:
            self.show_plan(local_plan)
            return
        if len(ai_files) > AI_MAX_FILES:
            self.show_plan(local_plan, f"AI naming handles up to {AI_MAX_FILES:,} files.")
            return

        folder, model = self.folder, self.settings["ai_model"]
        dialog = ConfirmSendDialog(
            len(ai_files),
            lambda excerpts: build_payload(folder, ai_files, excerpts),
            model,
            self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self.show_home()
            return
        if not dialog.use_ai:
            self.show_plan(local_plan)
            return

        reviewed = dialog.payload
        excerpts = dialog.excerpts.isChecked()
        instructions = dialog.instructions.text().strip()

        def ask_ai(report):
            payload = reviewed or build_payload(folder, ai_files, excerpts)

            def before_batch(number, total):
                # Stops further (billed) requests once the user cancels.
                raise_if_cancelled(cancel_event)
                report((number - 1) * 100 // total, f"Part {number} of {total}. This can take a while.")

            def fetch():
                return request_plan_in_batches(api_key, model, payload, instructions, before_batch)

            key = request_key(model, payload, instructions)
            response, reused = reuse_or_request(cache_path, key, fetch)
            ai_plan = build_ai_plan(folder, payload, response)
            # The same rules as without AI place the files; AI supplies the names.
            plan = build_taxonomy_plan(
                folder, eligible_files(files), cancel_event=cancel_event,
                sort_by_type=sort_by_type, duplicate_groups=duplicate_groups,
                suggestions={move["source"]: move["destination"] for move in ai_plan["moves"]},
                protected=code_safe,
            )
            return {**plan, "conflicts": ai_plan["conflicts"] + plan["conflicts"], "reused": reused}

        cancel_event = self.cancel_event
        cache_path = self.store.directory / "ai_cache.json"
        sort_by_type = self.settings["taxonomy"]
        duplicate_groups = results["duplicates"]["groups"] if results["duplicates"] else ()
        self._show_loading("Getting AI suggestions", "This can take a minute.", busy=True)
        self.task = BackgroundTask(
            self, ask_ai, self.show_plan, self._on_ai_failed,
            lambda _value, message: self.loading_status.setText(message),
        )

    def _on_ai_failed(self, error: Exception):
        QMessageBox.warning(self, "AI was not available", str(error))
        self.show_plan(self.results["local_plan"], "Showing suggestions made without AI.")

    # Plan preview

    def show_plan(self, plan: dict, note: str = ""):
        self.plan = plan
        self.moves = plan["moves"]
        conflicts = plan["conflicts"]
        code_safe = len(self.results["code_safe"])
        if self.moves:
            summary = plural(len(self.moves), "suggested change")
        elif not eligible_files(self.results["inventory"]["files"]):
            summary = "No files to organize in this folder"
        elif code_safe == len(self._movable_paths()):
            summary = "Nothing to change. Code and projects are left as they are so they keep working."
        elif plan is self.results["local_plan"] and not self.settings["taxonomy"]:
            summary = "Nothing to rename or move. Turn on Taxonomy to sort by type."
        else:
            summary = "Nothing to change. This folder is already organized."
        if code_safe and code_safe < len(self._movable_paths()):
            summary += f" · {plural(code_safe, 'code or project file')} left in place"
        duplicate_count = sum(
            move["destination"].startswith(f"{DUPLICATES_FOLDER}/") for move in self.moves
        )
        if duplicate_count:
            copies = "copy" if duplicate_count == 1 else "copies"
            summary += f" · {duplicate_count} extra {copies} to Duplicates"
        if plan.get("reused"):
            summary += " · Same AI answer as last time; nothing was sent"
        if conflicts:
            summary += f" · {len(conflicts)} skipped for safety"
        self.plan_summary.setText(summary)
        self.plan_summary.setToolTip(
            "\n".join(f'{item["source"]}: {item["reason"]}' for item in conflicts[:20])
        )
        self.plan_note.setText(note)
        self.plan_note.setVisible(bool(note))

        self.tabs.clear()
        self.tabs.addTab(self.compare_page, "Before / After")
        self._add_duplicates_tab()
        self._add_sizes_tab()
        self.tabs.tabBar().setVisible(self.tabs.count() > 1)
        self.name_legend.show_example(self.moves)
        self.before_tree.load(self.folder, self._paths(), self.moves, self._large_paths())
        self.taxonomy_button.setVisible(
            plan is self.results["local_plan"] and not self.settings["taxonomy"] and not self.moves
            and any(path not in self.results["code_safe"] for path in self._movable_paths())
        )
        # Undo is available only once changes have been applied to this folder.
        self.history_button.setEnabled(bool(self._folder_history()))
        self.stack.setCurrentWidget(self.preview_page)

    def _paths(self) -> list[str]:
        return [record["relative_path"] for record in self.results["inventory"]["files"]]

    def _movable_paths(self) -> list[str]:
        return [record["relative_path"] for record in eligible_files(self.results["inventory"]["files"])]

    def _large_paths(self) -> set[str]:
        return {record["relative_path"] for record in self.results["large_files"]["files"]}

    def turn_on_taxonomy(self):
        self.settings["taxonomy"] = True
        self.store.save(self.settings)
        self.start_scan(self.folder)

    def _on_selection_changed(self):
        selected = self.before_tree.selected_moves()
        self.after_tree.load(self.folder, self._paths(), selected, self._large_paths())
        self.apply_button.setEnabled(bool(selected))

    def show_why(self):
        used_ai = self.plan is not self.results["local_plan"]
        WhyDialog(used_ai, self.settings, self).exec()

    def _fill(self, table, rows: list[tuple[str, str]]):
        table.setRowCount(len(rows))
        for row, values in enumerate(rows):
            for column, value in enumerate(values):
                table.setItem(row, column, QTableWidgetItem(value))

    def _add_duplicates_tab(self):
        duplicates = self.results["duplicates"]
        if not duplicates or not duplicates["groups"]:
            return
        extras = {move["source"] for move in self.results["local_plan"]["duplicate_moves"]}
        self._fill(self.duplicates_table, [
            (path, str(number), self._duplicate_role(path, extras))
            for number, group in enumerate(duplicates["groups"], start=1)
            for path in group["files"]
        ])
        self.tabs.addTab(self.duplicates_table, f'Duplicates ({duplicates["duplicate_file_count"]})')

    @staticmethod
    def _duplicate_role(path: str, extras: set[str]) -> str:
        if path in extras:
            return "Move to Duplicates"
        return "Already set aside" if in_duplicates_folder(path) else "Keep"

    def _add_sizes_tab(self):
        files = self.results["inventory"]["files"]
        if not files:
            return
        large = self.results["large_files"]
        self.sizes_page.load(files, large)
        count = large["large_file_count"]
        title = f"Large files ({count})" if count else "File sizes"
        if large["low_disk_space"]:
            title += " · Low disk space"
        self.tabs.addTab(self.sizes_page, title)

    def _move_files(self, title: str, work, on_success, on_failure_page: QWidget):
        """Move files off the UI thread; the window cannot be closed until it finishes."""
        def succeeded(result):
            self.moving = False
            on_success(result)

        def failed(error: Exception):
            self.moving = False
            # Some operations may have completed before the failure.
            self.history = load_history(str(self.store.undo_path))
            self._refresh_history()
            self.stack.setCurrentWidget(on_failure_page)
            QMessageBox.critical(self, "Could not move the files", str(error))

        self.moving = True
        self._show_loading(title, "Please keep Foldorg open.", busy=True)
        self.cancel_button.setVisible(False)
        self.task = BackgroundTask(self, lambda _report: work(), succeeded, failed)

    def closeEvent(self, event):
        if self.moving:
            event.ignore()
        else:
            super().closeEvent(event)

    def confirm_apply(self, count: int) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle("Apply Changes")
        box.setText(f"Are you sure you want to move or rename {plural(count, 'file')}?")
        box.setInformativeText("You can undo this afterwards.")
        apply = box.addButton("Apply Changes", QMessageBox.AcceptRole)
        # Named before it is added so the secondary style applies.
        back = QPushButton("Back to Review")
        back.setObjectName("secondary")
        box.addButton(back, QMessageBox.RejectRole)
        box.setDefaultButton(back)
        box.setEscapeButton(back)
        box.exec()
        return box.clickedButton() is apply

    def apply_plan(self):
        selected = self.before_tree.selected_moves()
        if not selected or not self.confirm_apply(len(selected)):
            return
        folder, undo_path = self.folder, str(self.store.undo_path)

        def work():
            journal = apply_moves(folder, selected)
            entry = {
                "root": folder,
                "applied_at": datetime.now().isoformat(timespec="seconds"),
                "journal": journal,
            }
            history = load_history(undo_path) + [entry]
            save_history(undo_path, history)
            return history

        def done(history):
            self.history = history
            moved = len(history[-1]["journal"])
            self._show_history("All done", f"{plural(moved, 'file')} organized.")

        self._move_files("Applying changes", work, done, self.preview_page)

    # Undo and history

    def _folder_history(self) -> list[dict]:
        folder = os.path.normcase(self.folder or "")
        return [entry for entry in self.history if os.path.normcase(entry["root"]) == folder]

    def _refresh_history(self):
        entries = self._folder_history()
        self.history_list.clear()
        for number, entry in reversed(list(enumerate(entries, 1))):
            when = entry.get("applied_at", "").replace("T", " ")[:16]
            self.history_list.addItem(
                f"{number}.  {plural(len(entry['journal']), 'file')} changed   {when}"
            )
        self.history_list.setVisible(bool(entries))
        self.undo_last_button.setEnabled(bool(entries))
        self.undo_all_button.setEnabled(bool(entries))

    def _show_history(self, title: str, message: str, can_go_back: bool = False):
        self.done_title.setText(title)
        self.done_text.setText(message)
        self.back_button.setVisible(can_go_back)
        self._refresh_history()
        self.stack.setCurrentWidget(self.done_page)

    def open_history(self):
        self._show_history("Undo & History", f"Changes applied to “{Path(self.folder).name}”", True)

    def back_to_review(self):
        self.stack.setCurrentWidget(self.preview_page)

    def confirm_undo_all(self):
        count = len(self._folder_history())
        answer = QMessageBox.question(
            self,
            "Undo All",
            f"Undo all {plural(count, 'operation')} on this folder?\n\n{self.folder}",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.undo(everything=True)

    def undo(self, everything: bool = False):
        entries = self._folder_history()
        if not entries:
            return
        # Newest first, saving after each so a failure leaves an accurate history.
        targets = entries[::-1] if everything else entries[-1:]
        history, undo_path = list(self.history), str(self.store.undo_path)

        def work():
            for entry in targets:
                undo_moves(entry["root"], entry["journal"])
                history.remove(entry)
                save_history(undo_path, history)
            return history

        def done(remaining):
            self.history = remaining
            message = "Your files and folders are back the way they were."
            if self._folder_history():
                message = "The last operation was undone."
            self._show_history("Changes undone", message)

        self._move_files("Undoing changes", work, done, self.done_page)
