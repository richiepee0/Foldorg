from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QLabel, QLineEdit, QVBoxLayout,
)


class SettingsDialog(QDialog):
    def __init__(self, settings: dict, parent=None, has_api_key: bool = False):
        super().__init__(parent)
        self.setWindowTitle("Foldorg Settings")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        heading = QLabel("Settings")
        heading.setObjectName("heading")
        layout.addWidget(heading)

        self.duplicates = QCheckBox("Find duplicate files")
        self.duplicates.setChecked(bool(settings.get("duplicate_detection", True)))
        self.taxonomy = QCheckBox("Taxonomy: sort into Documents, Images, Videos…")
        self.taxonomy.setChecked(bool(settings.get("taxonomy", True)))
        layout.addWidget(self.duplicates)
        layout.addWidget(self.taxonomy)

        ai_help = QLabel("OpenAI API key (optional, only for AI naming)")
        ai_help.setWordWrap(True)
        layout.addSpacing(8)
        layout.addWidget(ai_help)
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.Password)
        self.api_key.setPlaceholderText(
            "Key saved. Leave blank to keep it." if has_api_key else "Paste your OpenAI API key"
        )
        layout.addWidget(self.api_key)
        self.remove_key = QCheckBox("Remove saved key")
        self.remove_key.setVisible(has_api_key)
        layout.addWidget(self.remove_key)
        layout.addWidget(QLabel("Model"))
        self.model = QLineEdit(settings.get("ai_model", ""))
        layout.addWidget(self.model)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addSpacing(8)
        layout.addWidget(buttons)

    def values(self) -> dict:
        return {
            "duplicate_detection": self.duplicates.isChecked(),
            "taxonomy": self.taxonomy.isChecked(),
            "ai_model": self.model.text().strip(),
        }
