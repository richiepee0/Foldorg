import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from foldorg.ui.main_window import MainWindow
from foldorg.ui.theme import RESOURCES


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Foldorg")
    app.setOrganizationName("Foldorg")
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(str(RESOURCES / "foldorg.ico")))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
