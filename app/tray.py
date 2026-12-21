"""Icon in the notification area: control Ghosted with its window hidden."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from . import brand, effects
from .i18n import register, tr

register({
    "Open Ghosted": "Abrir Ghosted",
    "Quit": "Salir",
    "Turn camera off": "Apagar cámara",
    "Turn camera on": "Encender cámara",
    "Camera off": "Cámara apagada",
})

DOT = {"live": "#34d399", "capturing": "#60a5fa", "vanishing": "#b49bff", "gone": "#fbbf24", "returning": brand.CYAN}


def _icon(state: str) -> QIcon:
    """Logo with a colored dot; faded while the camera is off."""
    icon = QIcon()
    for size in (16, 24, 32, 48):
        pm = QPixmap(size, size)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(0.4 if state == "off" else 1.0)
        p.drawPixmap(0, 0, brand.logo_pixmap(size))
        if state in DOT:
            d = size * 0.42
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#0b0c10"))
            p.drawEllipse(int(size - d), int(size - d), int(d), int(d))
            p.setBrush(QColor(DOT[state]))
            m = max(1, size * 0.06)
            p.drawEllipse(int(size - d + m), int(size - d + m), int(d - 2 * m), int(d - 2 * m))
        p.end()
        icon.addPixmap(pm)
    return icon


class Tray(QSystemTrayIcon):
    def __init__(self, win, style: str, state_labels: dict[str, str], fx_names: dict[str, str]) -> None:
        super().__init__(win)
        self.win = win
        self.state_labels = state_labels
        self._state = ""
        self._icons: dict[str, QIcon] = {}
        self.menu = QMenu()
        self.menu.setStyleSheet(style)
        add = self.menu.addAction
        self.a_open = add(tr("Open Ghosted"), win.show_window)
        self.menu.setDefaultAction(self.a_open)
        self.menu.addSeparator()
        self.a_vanish = add(tr("Vanish"), lambda: win._on_trigger("exit", tr("button")))
        self.a_back = add(tr("Come back"), lambda: win._on_trigger("return", tr("button")))
        self.in_menu = self.menu.addMenu(tr("Vanish in…"))
        for secs in win.DELAYS:
            self.in_menu.addAction(tr("{n} seconds").format(n=secs), lambda s=secs: win.vanish_in(s))
        self.fx_menu = self.menu.addMenu(tr("Effect"))
        self.fx_group = QActionGroup(self)
        self.fx_actions: dict[str, QAction] = {}
        for cat, keys in effects.CATEGORIES:
            sub = self.fx_menu.addMenu(tr(cat))
            for k in keys:
                if k in effects.EFFECTS:
                    self._add_effect(sub, k, fx_names)
        self.fx_menu.addSeparator()
        self._add_effect(self.fx_menu, "random", fx_names)
        self.a_rec = add(tr("Record clip"), win._toggle_clip)
        self.menu.addSeparator()
        self.a_cam = add(tr("Turn camera off"), win.toggle_camera)
        add(tr("Quit"), win.quit_app)
        self.menu.aboutToShow.connect(self._sync)
        self.setContextMenu(self.menu)
        self.activated.connect(self._on_activated)
        self.set_state("off")

    def _add_effect(self, menu: QMenu, key: str, names: dict[str, str]) -> None:
        a = menu.addAction(tr(names.get(key, key)), lambda: self.win.choose_effect(key))
        a.setCheckable(True)
        self.fx_group.addAction(a)
        self.fx_actions[key] = a

    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.win.show_window()

    def _sync(self) -> None:
        on = self._state != "off"
        self.a_vanish.setEnabled(self._state in ("live", "returning"))
        self.in_menu.setEnabled(self.a_vanish.isEnabled())
        self.a_back.setEnabled(self._state in ("gone", "vanishing"))
        self.a_rec.setEnabled(on)
        self.a_rec.setText(tr("Stop recording") if self.win.recording else tr("Record clip"))
        self.a_cam.setText(tr("Turn camera off") if on else tr("Turn camera on"))
        a = self.fx_actions.get(self.win.fx_grid.value())
        if a is not None:
            a.setChecked(True)

    def set_state(self, state: str) -> None:
        if state == self._state:
            return
        self._state = state
        if state not in self._icons:
            self._icons[state] = _icon(state)
        self.setIcon(self._icons[state])
        label = tr("Camera off") if state == "off" else tr(self.state_labels.get(state, ""))
        self.setToolTip(f"{brand.APP_NAME} · {label}")
        if self.menu.isVisible():
            self._sync()
