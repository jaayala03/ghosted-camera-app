import sys

from PySide6.QtWidgets import QApplication

from app import brand
from app.gui import MainWindow


def main() -> None:
    if sys.platform == "win32":  # own taskbar icon (not Python's)
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ghosted.app")
        except Exception:  # noqa: BLE001
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(brand.APP_NAME)
    app.setWindowIcon(brand.app_icon())
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
