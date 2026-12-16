from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QVBoxLayout, QFrame


class SettingsDialog(QDialog):
    def __init__(self, settings: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Foldorg Settings")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        heading = QLabel("Analysis preferences")
        heading.setObjectName("dialogHeading")
        description = QLabel(
            "Choose which optional analyses Foldorg performs whenever you select a folder. "
            "The basic file inventory is always collected."
        )
        description.setObjectName("mutedText")
        description.setWordWrap(True)
        layout.addWidget(heading)
        layout.addWidget(description)

        self.duplicates = QCheckBox("Duplicate Detection")
        self.duplicates.setChecked(bool(settings.get("duplicate_detection", True)))
        duplicate_help = QLabel(
            "Find exact duplicate files by comparing their contents with SHA-256. "
            "Files are reported, never deleted automatically."
        )
        duplicate_help.setObjectName("mutedText")
        duplicate_help.setWordWrap(True)

        self.taxonomy = QCheckBox("Taxonomy")
        self.taxonomy.setChecked(bool(settings.get("taxonomy", True)))
        taxonomy_help = QLabel(
            "Group file types into standard categories such as Presentations, Images, "
            "Audio, Videos, Documents, Spreadsheets and PDFs."
        )
        taxonomy_help.setObjectName("mutedText")
        taxonomy_help.setWordWrap(True)

        layout.addWidget(self.duplicates)
        layout.addWidget(duplicate_help)
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setObjectName("subtleDivider")
        layout.addWidget(divider)
        layout.addWidget(self.taxonomy)
        layout.addWidget(taxonomy_help)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addSpacing(8)
        layout.addWidget(buttons)

    def values(self) -> dict:
        return {
            "duplicate_detection": self.duplicates.isChecked(),
            "taxonomy": self.taxonomy.isChecked(),
        }
