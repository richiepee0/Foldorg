"""Short, plain-language instructions for the plan screen."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout


def explanation(used_ai: bool, settings: dict) -> str:
    def off(enabled: bool) -> str:
        return "" if enabled else " <i>(turned off in Settings)</i>"

    taxonomy_note = off(settings["taxonomy"])
    names_note = " <i>(suggested by AI in this plan)</i>" if used_ai else ""
    return (
        f"<h3>Duplicates{off(settings['duplicate_detection'])}</h3>"
        "<p>Files with exactly the same content, even if their names differ. One copy stays "
        "and the extra copies go to a <b>Duplicates</b> folder. Nothing is deleted.</p>"
        f"<h3>Taxonomy{taxonomy_note}</h3>"
        "<p>Sorting files into groups by what kind of file they are, such as Documents, "
        "Images, Videos, Audio, Spreadsheets and Presentations, then by year. The year comes "
        "from a date in the file name, or else from when the file was last changed. Files "
        "Foldorg does not recognize, and hidden or system files, stay where they are.</p>"
        "<h3>Code and projects</h3>"
        "<p>Code files are never moved or renamed, and a folder holding a project (for "
        "example one with <i>package.json</i>) is left as it is, so it keeps working.</p>"
        f"<h3>File names{names_note}</h3>"
        "<p>Underscores and extra spaces are removed and words are capitalized, so "
        "<i>file_1.txt</i> becomes <i>File 1.txt</i>. AI names read <i>Title - Detail</i>. "
        "Unrecognized files keep their names.</p>"
        "<p>The same folder gives the same suggestions. An AI answer is saved and reused "
        "until the files or your instructions change.</p>"
        "<h3>Preview</h3>"
        "<p><b>Before</b> is your folder today. <b>After</b> is how it will look. "
        "Untick anything under Before that should stay as it is. Large files "
        "(100 MB or more) are shown in red.</p>"
        "<p>Nothing changes until you select <b>Apply Changes</b> and confirm. Folders left "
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
