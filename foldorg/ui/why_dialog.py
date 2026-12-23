"""Short, plain-language instructions for the plan screen."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout


def explanation(used_ai: bool, settings: dict) -> str:
    def off(enabled: bool) -> str:
        return "" if enabled else " <i>(turned off in Settings)</i>"

    taxonomy_note = " <i>(not used for this plan; AI suggested it)</i>" if used_ai else (
        off(settings["taxonomy"])
    )
    return (
        f"<h3>Duplicates{off(settings['duplicate_detection'])}</h3>"
        "<p>Files with exactly the same content, even if their names differ. "
        "Foldorg lists them for you and never deletes them.</p>"
        f"<h3>Taxonomy{taxonomy_note}</h3>"
        "<p>Sorting files into groups by what kind of file they are, such as Documents, "
        "Images, Videos, Audio, Spreadsheets and Presentations. Files Foldorg does not "
        "recognize, and hidden or system files, stay where they are.</p>"
        "<h3>Preview</h3>"
        "<p><b>Before</b> is your folder today. <b>After</b> is how it will look. "
        "Untick anything under Before that should not move.</p>"
        "<p>Nothing moves until you select <b>Apply Changes</b> and confirm. Folders left "
        "empty are removed. <b>Undo &amp; History</b> puts everything back.</p>"
    )


class WhyDialog(QDialog):
    def __init__(self, used_ai: bool, settings: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Why?")
        self.resize(540, 500)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        text = QTextBrowser()
        text.setHtml(explanation(used_ai, settings))
        layout.addWidget(text)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
