"""Setup guide shown the first time: camera, empty room, phrase, and picking the camera in the call."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import vcam
from .gui import BORDER, CYAN, STYLE, SURFACE, NoWheel, Preview
from .i18n import register, tr

register({
    "Set up Ghosted": "Configurar Ghosted",
    "Step {n} of {total}": "Paso {n} de {total}",
    "Next": "Siguiente",
    "Previous": "Atrás",
    "Finish": "Terminar",
    "Skip the guide": "Saltar la guía",
    "Do it later": "Hacerlo después",
    "Choose your camera": "Elige tu cámara",
    "This is how others will see you. Pick the webcam you use in your calls.":
        "Así te verán los demás. Elige la webcam que usas en tus llamadas.",
    "Capture your empty room": "Captura tu cuarto vacío",
    "This is what makes the vanish look real: when you disappear, people see your room without you. "
    "Press the button, step out of the shot and wait for the countdown.":
        "Es lo que hace que la desaparición parezca real: cuando te esfumas, los demás ven tu cuarto sin ti. "
        "Pulsa el botón, sal del encuadre y espera la cuenta atrás.",
    "Capture my room": "Capturar mi cuarto",
    "Capture again": "Capturar de nuevo",
    "Not captured yet.": "Aún sin capturar.",
    "Room captured. If you were still in the shot, capture it again.":
        "Cuarto capturado. Si aún salías en el encuadre, captúralo de nuevo.",
    "Try your phrase": "Prueba tu frase",
    "Say <b>«{out}»</b> to vanish and <b>«{back}»</b> to come back. You can change the phrases later in the Control tab.":
        "Di <b>«{out}»</b> para esfumarte y <b>«{back}»</b> para volver. Puedes cambiar las frases después en la pestaña Control.",
    "Add your phrases in the Control tab. For now, try the buttons.":
        "Añade tus frases en la pestaña Control. Por ahora, prueba los botones.",
    "Voice is off. Try the buttons, or turn it on in the Control tab.":
        "La voz está desactivada. Prueba los botones, o actívala en la pestaña Control.",
    "You vanished": "Te esfumaste",
    "You came back": "Volviste",
    "Microphone level": "Nivel del micrófono",
    "Use it in your call": "Úsalo en tu llamada",
    "In your video call app, choose <b>{name}</b> as the camera:": "En tu app de videollamadas, elige <b>{name}</b> como cámara:",
    "Settings → Video → Camera": "Ajustes → Video → Cámara",
    "Settings → Devices → Camera": "Configuración → Dispositivos → Cámara",
    "User Settings → Voice & Video → Camera": "Ajustes de usuario → Voz y video → Cámara",
    "If it isn't in the list, close and reopen the browser or the app.":
        "Si no aparece en la lista, cierra y vuelve a abrir el navegador o la app.",
    "Connected: an app is using {name}.": "Conectado: una app está usando {name}.",
    "Waiting for an app to open {name}… You can finish now and do it in your next call.":
        "Esperando a que una app abra {name}… Puedes terminar ahora y hacerlo en tu próxima llamada.",
})


class SetupGuide(QDialog):
    """Mirrors the main window (preview, state, microphone) with a timer, so it survives engine restarts."""

    def __init__(self, win) -> None:
        super().__init__(win)
        self.win = win
        self.setWindowTitle(tr("Set up Ghosted"))
        self.setStyleSheet(STYLE)
        self.setMinimumSize(720, 620)
        self.resize(800, 700)
        self._vanished = self._returned = False

        v = QVBoxLayout(self)
        v.setContentsMargins(28, 22, 28, 20)
        v.setSpacing(12)
        self.step_lbl = QLabel(objectName="muted")
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.title = QLabel(objectName="appName")
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setMinimumHeight(44)
        self.text.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.preview = Preview()
        self.preview.setMinimumSize(480, 270)
        self.steps = QStackedWidget()
        self.steps.setFixedHeight(96)
        self.apps = self._apps_page()
        v.addWidget(self.step_lbl)
        v.addWidget(self.bar)
        v.addWidget(self.title)
        v.addWidget(self.text)
        v.addWidget(self.preview, 1)
        v.addWidget(self.apps, 1)
        v.addWidget(self.steps)

        out, back = win.exit_box.phrases(), win.return_box.phrases()
        if not win.cfg.voice_enabled:
            say = tr("Voice is off. Try the buttons, or turn it on in the Control tab.")
        elif not (out and back):
            say = tr("Add your phrases in the Control tab. For now, try the buttons.")
        else:
            say = tr("Say <b>«{out}»</b> to vanish and <b>«{back}»</b> to come back. "
                     "You can change the phrases later in the Control tab.").format(out=out[0], back=back[0])
        self.pages = [
            (tr("Choose your camera"), tr("This is how others will see you. Pick the webcam you use in your calls."), self._camera_page()),
            (tr("Capture your empty room"),
             tr("This is what makes the vanish look real: when you disappear, people see your room without you. "
                "Press the button, step out of the shot and wait for the countdown."), self._room_page()),
            (tr("Try your phrase"), say, self._phrase_page()),
            (tr("Use it in your call"),
             tr("In your video call app, choose <b>{name}</b> as the camera:").format(name=vcam.device_name()), self._call_page()),
        ]
        for _title, _text, w in self.pages:
            self.steps.addWidget(w)
        self.bar.setRange(0, len(self.pages))

        nav = QHBoxLayout()
        self.skip = QPushButton(tr("Skip the guide"), objectName="ghost")
        self.skip.clicked.connect(self.reject)
        self.prev = QPushButton(tr("Previous"))
        self.prev.clicked.connect(lambda: self.go(self.steps.currentIndex() - 1))
        self.next = QPushButton(objectName="primary")
        self.next.setMinimumWidth(170)
        self.next.clicked.connect(self._on_next)
        for b in (self.skip, self.prev, self.next):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setAutoDefault(False)
        nav.addWidget(self.skip)
        nav.addStretch()
        nav.addWidget(self.prev)
        nav.addWidget(self.next)
        v.addLayout(nav)

        self.timer = QTimer(self, interval=33, timeout=self._tick)
        self.timer.start()
        self.go(0)

    # ------------------------------------------------------------------ pages
    def _camera_page(self) -> QWidget:
        w = QWidget()
        h = QVBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        self.cam = QComboBox()
        src = self.win.cam_combo
        for i in range(src.count()):
            self.cam.addItem(src.itemText(i))
        self.cam.setCurrentIndex(src.currentIndex())
        self.cam.currentIndexChanged.connect(src.setCurrentIndex)  # the main window restarts the camera
        self.cam.installEventFilter(NoWheel(self))
        self.cam_msg = QLabel(objectName="muted")
        self.cam_msg.setWordWrap(True)
        h.addWidget(self.cam)
        h.addWidget(self.cam_msg)
        h.addStretch()
        return w

    def _room_page(self) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(14)
        self.cap = QPushButton()
        self.cap.setAutoDefault(False)
        self.cap.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cap.clicked.connect(lambda: self.win.engine and self.win.engine.capture_background())
        self.room_msg = QLabel()
        self.room_msg.setWordWrap(True)
        h.addWidget(self.cap)
        h.addWidget(self.room_msg, 1)
        return w

    def _phrase_page(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        self.level = QProgressBar()
        self.level.setRange(0, 100)
        self.level.setTextVisible(False)
        self.level.setFixedWidth(110)
        self.heard = QLabel("—", objectName="heard")
        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(QLabel(tr("Microphone level"), objectName="muted"))
        top.addWidget(self.level)
        top.addWidget(self.heard, 1)
        self.done_out, self.done_in = QLabel(), QLabel()
        self.try_out = QPushButton(tr("Vanish"))
        self.try_out.clicked.connect(lambda: self.win._on_trigger("exit", tr("button")))
        self.try_back = QPushButton(tr("Come back"))
        self.try_back.clicked.connect(lambda: self.win._on_trigger("return", tr("button")))
        low = QHBoxLayout()
        low.setSpacing(18)
        low.addWidget(self.done_out)
        low.addWidget(self.done_in)
        low.addStretch()
        for b in (self.try_out, self.try_back):
            b.setAutoDefault(False)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            low.addWidget(b)
        v.addLayout(top)
        v.addLayout(low)
        return w

    def _apps_page(self) -> QWidget:
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(10)
        apps = (
            ("Google Meet", tr("Settings → Video → Camera")),
            ("Zoom", tr("Settings → Video → Camera")),
            ("Microsoft Teams", tr("Settings → Devices → Camera")),
            ("Discord", tr("User Settings → Voice & Video → Camera")),
        )
        for i, (name, path) in enumerate(apps):
            card = QWidget(objectName="appCard")
            card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
            card.setStyleSheet(f"QWidget#appCard {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}")
            c = QVBoxLayout(card)
            c.setContentsMargins(18, 14, 18, 14)
            c.addWidget(QLabel(name, objectName="section"))
            lbl = QLabel(path)
            lbl.setStyleSheet(f"color: {CYAN};")
            lbl.setWordWrap(True)
            c.addWidget(lbl)
            g.addWidget(card, i // 2, i % 2)
        g.setRowStretch(2, 1)
        return w

    def _call_page(self) -> QWidget:
        w = QWidget()
        h = QVBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        self.call_msg = QLabel()
        self.call_msg.setWordWrap(True)
        tip = QLabel(tr("If it isn't in the list, close and reopen the browser or the app."), objectName="muted")
        tip.setWordWrap(True)
        h.addWidget(self.call_msg)
        h.addWidget(tip)
        h.addStretch()
        return w

    # ------------------------------------------------------------------ navigation
    def go(self, i: int) -> None:
        i = max(0, min(i, len(self.pages) - 1))
        title, text, _ = self.pages[i]
        self.steps.setCurrentIndex(i)
        self.step_lbl.setText(tr("Step {n} of {total}").format(n=i + 1, total=len(self.pages)))
        self.bar.setValue(i + 1)
        self.title.setText(title)
        self.text.setText(text)
        last = i == len(self.pages) - 1
        self.preview.setVisible(not last)
        self.apps.setVisible(last)
        self.prev.setVisible(i > 0)
        self.skip.setVisible(not last)
        self._tick()

    def _on_next(self) -> None:
        i = self.steps.currentIndex()
        if i == len(self.pages) - 1:
            self.accept()
        else:
            self.go(i + 1)

    # ------------------------------------------------------------------ live state
    @staticmethod
    def _mark(lbl: QLabel, on: bool, text: str) -> None:
        lbl.setText(f"<span style='color:{'#34d399' if on else '#6b7080'}'>{'✓' if on else '○'}</span>&nbsp; {text}")

    def _tick(self) -> None:
        src, p = self.win.preview, self.preview
        p.img, p.state, p.count, p.fps, p.zoom, p.placeholder = src.img, src.state, src.count, src.fps, src.zoom, src.placeholder
        p.update()
        i = self.steps.currentIndex()
        capturing = src.state == "capturing"
        self.prev.setEnabled(not capturing)
        self.next.setEnabled(not capturing)
        label = tr("Next")
        if i == 0:
            self.cam_msg.setText("" if src.img is not None else self.win.msg.text())
        elif i == 1:
            room = self.win._plate_img is not None
            self.cap.setText(tr("Capture again") if room else tr("Capture my room"))
            self.cap.setEnabled(src.img is not None and src.state == "live")
            if not capturing:
                self._mark(self.room_msg, room,
                           tr("Room captured. If you were still in the shot, capture it again.") if room else tr("Not captured yet."))
            if not room:
                label = tr("Do it later")
        elif i == 2:
            self._vanished |= src.state in ("vanishing", "gone")
            self._returned |= self._vanished and src.state == "returning"
            self._mark(self.done_out, self._vanished, tr("You vanished"))
            self._mark(self.done_in, self._returned, tr("You came back"))
            self.level.setValue(self.win.level.value())
            self.heard.setText(self.win.heard.text())
            self.try_out.setEnabled(self.win.vanish_btn.isEnabled())
            self.try_back.setEnabled(self.win.back_btn.isEnabled())
        else:
            label = tr("Finish")
            active = self.win.engine.call_active if self.win.engine is not None else None
            if active is None:  # can't tell with this virtual camera
                self.call_msg.setText("")
            else:
                text = (tr("Connected: an app is using {name}.") if active else
                        tr("Waiting for an app to open {name}… You can finish now and do it in your next call."))
                self._mark(self.call_msg, active, text.format(name=vcam.DEVICE_NAME))
        if self.next.text() != label:
            self.next.setText(label)

    def done(self, r: int) -> None:
        self.timer.stop()
        # Don't leave the user invisible after the test.
        if self.win.preview.state in ("gone", "vanishing") and self.win.engine:
            self.win.engine.come_back()
        super().done(r)
