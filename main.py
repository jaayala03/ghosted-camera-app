import sys

from PySide6.QtWidgets import QApplication

from app import brand, gui
from app.system import TRAY_ARG, SingleInstance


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
    app.setQuitOnLastWindowClosed(False)  # the window can hide in the notification area

    instance = SingleInstance(gui.show_current)
    if not instance.acquire():
        return
    gui.start(instance, hidden=TRAY_ARG in sys.argv[1:])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
