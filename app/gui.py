"""Main window (PySide6). All visible text is English and translated with i18n.tr()."""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, QUrl, QVariantAnimation, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QDesktopServices,
    QFont,
    QIcon,
    QImage,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractScrollArea,
    QAbstractSpinBox,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLayout,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import backgrounds as bg_presets
from . import brand, clips, effects, i18n, sounds, system, updater, vcam
from .config import ASSETS_DIR, VOSK_MODELS, Config
from .devices import list_cameras, list_microphones
from .engine import OUT_H, OUT_W, VideoEngine, to_qimage
from .gestures import GestureWatcher
from .i18n import tr
from .speech import PhraseListener
from .tray import Tray

ASSETS = ASSETS_DIR.as_posix()

# ---------------------------------------------------------------- UI translations
i18n.register({
    "Vanish from your video calls": "Desaparece de tus videollamadas",
    "LIVE": "EN CÁMARA",
    "VANISHING": "ESFUMÁNDOTE",
    "OFF CAMERA": "FUERA DE CÁMARA",
    "COMING BACK": "REAPARECIENDO",
    "CAPTURING BACKGROUND": "CAPTURANDO FONDO",
    "Starting camera…": "Iniciando cámara…",
    "No cameras found.": "No se encontraron cámaras.",
    "Step out of the shot": "Sal del encuadre",
    "Capturing… stay out": "Capturando… no entres",
    "Vanish": "Esfumarme",
    "Come back": "Volver",
    "or": "o",
    "vanish": "esfumarte",
    "come back": "volver",
    "Microphone": "Micrófono",
    "Effect": "Efecto",
    "Background": "Fondo",
    "Image": "Imagen",
    "Voice": "Voz",
    "Camera": "Cámara",
    "Exit effect": "Efecto de salida",
    "How you disappear. Coming back plays the same effect in reverse.": "Cómo desapareces. Al volver se usa el mismo efecto al revés.",
    "Duration": "Duración",
    "Output to the call": "Salida a la videollamada",
    "Send to the virtual camera": "Enviar a la cámara virtual",
    "In Google Meet: <b>Settings → Video → {name}</b>": "En Google Meet: <b>Configuración → Vídeo → {name}</b>",
    "What others see behind you and when you vanish.": "Lo que ven los demás detrás de ti y cuando te esfumas.",
    "Intensity": "Intensidad",
    "Change image…": "Cambiar imagen…",
    "Empty room": "Habitación vacía",
    "Needed to vanish with the real background.": "Necesaria para desaparecer con el fondo real.",
    "Not captured": "Sin capturar",
    "Capture background": "Capturar fondo",
    "Clear": "Borrar",
    "Framing": "Encuadre",
    "The camera follows you and crops like a camera operator.": "La cámara te sigue y recorta como un operador.",
    "Auto framing and tracking": "Encuadre automático y seguimiento",
    "Max zoom": "Zoom máx.",
    "Light and quality": "Luz y calidad",
    "Fixes exposure and color by measuring your face.": "Corrige exposición y color midiendo tu cara.",
    "Auto lighting": "Iluminación automática",
    "Fill light when backlit": "Luz de relleno a contraluz",
    "Sharpness": "Nitidez",
    "Voice activation": "Activación por voz",
    "Say a phrase and you vanish. Everything runs on your computer.": "Di una frase y te esfumas. Todo se procesa en tu equipo.",
    "Listen for phrases (offline)": "Escuchar frases (sin internet)",
    "Recognition language": "Idioma del reconocimiento",
    "System default": "Predeterminado del sistema",
    "Phrases to vanish": "Frases para esfumarte",
    "Phrases to come back": "Frases para volver",
    "Add a phrase to vanish…": "Añadir frase para esfumarte…",
    "Add a phrase to come back…": "Añadir frase para volver…",
    "Type a phrase and press Enter. Below the preview you'll see what the microphone hears.":
        "Escribe una frase y pulsa Enter. Debajo de la vista previa verás lo que entiende el micrófono.",
    "No phrases: add at least one.": "Sin frases: añade al menos una.",
    "Remove": "Quitar",
    "Add": "Añadir",
    "The webcam you use in the call.": "La webcam que usas en la llamada.",
    "Device": "Dispositivo",
    "Capture resolution": "Resolución de captura",
    "The call output is 1280x720; capturing at 1080p gives auto framing room.":
        "La salida a Meet es 1280x720; capturar a 1080p da margen al encuadre automático.",
    "Mirror": "Espejo",
    "Show detected silhouette": "Ver silueta detectada",
    "Virtual camera": "Cámara virtual",
    "on": "activa",
    "off": "apagada",
    "(voice off)": "(voz desactivada)",
    "Listening…": "Escuchando…",
    "You vanish ({how})": "Te esfumas ({how})",
    "Back ({how})": "De vuelta ({how})",
    "button": "botón",
    "shortcut": "atajo",
    "Global shortcuts not available: {e}": "Atajos globales no disponibles: {e}",
    "Could not open that image.": "No se pudo abrir esa imagen.",
    "Choose background": "Elegir fondo",
    "Images (*.jpg *.jpeg *.png *.webp *.bmp)": "Imágenes (*.jpg *.jpeg *.png *.webp *.bmp)",
    "Press «Capture background» and step out of the shot: you'll have 5 seconds. Without it the app improvises and leftovers show.":
        "Pulsa «Capturar fondo» y sal del encuadre: tendrás 5 segundos. Sin fondo capturado la app lo improvisa y se notan restos.",
    "Background ready. If you move the camera or the light changes a lot, capture it again.":
        "Fondo listo. Si mueves la cámara o cambia mucho la luz, vuelve a capturarlo.",
    "The scenery changes with every random effect.": "El escenario cambia con cada efecto aleatorio.",
    "Now: <b>{theme}</b>, matching «{fx}».": "Ahora: <b>{theme}</b>, a juego con «{fx}».",
    "Now: <b>your real room</b>, so «{fx}» looks real.": "Ahora: <b>tu habitación real</b>, para que «{fx}» parezca real.",
    "Your room as it is. When you vanish, the empty room shows.": "Tu habitación tal cual. Al esfumarte se ve la habitación vacía.",
    "Automatic": "Automático",
    "Your image": "Tu imagen",
    "Random": "Aleatorio",
    "About": "Acerca de",
    "Language": "Idioma",
    "System language": "Idioma del sistema",
    "Version {v}": "Versión {v}",
    "Created by": "Creada por",
    "Website": "Sitio web",
    "Source code": "Código fuente",
    "Report a problem or suggest an idea": "Reportar un problema o sugerir una idea",
    "Support": "Soporte",
    "Free and open source under the {lic} license.": "Libre y de código abierto bajo la licencia {lic}.",
    "Close": "Cerrar",
    "Ghosted {v} is available.": "Ghosted {v} está disponible.",
    "Update now": "Actualizar ahora",
    "Download": "Descargar",
    "What's new": "Novedades",
    "Skip this version": "Omitir esta versión",
    "Downloading update… {p}%": "Descargando actualización… {p}%",
    "Installing… Ghosted will reopen by itself.": "Instalando… Ghosted se abrirá de nuevo solo.",
    "Update failed: {e}": "No se pudo actualizar: {e}",
    "You have the latest version ({v}).": "Tienes la última versión ({v}).",
    "Could not check for updates: {e}": "No se pudo buscar actualizaciones: {e}",
    "Updates": "Actualizaciones",
    "Check for updates automatically": "Buscar actualizaciones automáticamente",
    "Check now": "Buscar ahora",
    "Vanish in…": "Esfumarme en…",
    "{n} seconds": "{n} segundos",
    "Vanish in… (timer)": "Esfumarme en… (temporizador)",
    "Cancel the timer": "Cancelar el temporizador",
    "You vanish in {n} s…": "Te esfumas en {n} s…",
    "You come back in {n} s…": "Vuelves en {n} s…",
    "Timer canceled.": "Temporizador cancelado.",
    "timer": "temporizador",
    "gesture": "gesto",
    "Come back by itself": "Volver automáticamente",
    "Time away before you reappear, if you don't do it yourself.": "Tiempo fuera antes de reaparecer, si no lo haces tú.",
    "Never": "Nunca",
    "After {n} s": "Después de {n} s",
    "After {n} min": "Después de {n} min",
    "Control": "Control",
    "Gestures": "Gestos",
    "For when you can't talk. Hold the gesture for a second in front of the camera.":
        "Para cuando no puedes hablar. Mantén el gesto un segundo frente a la cámara.",
    "To vanish": "Para esfumarte",
    "To come back": "Para volver",
    "Off": "Desactivado",
    "Raise your open palm": "Levantar la palma abierta",
    "Cover your face with your hands": "Taparte la cara con las manos",
    "Favorites": "Favoritos",
    "A phrase or a shortcut that vanishes you with a specific effect.":
        "Una frase o un atajo que te esfuma con un efecto concreto.",
    "Add a favorite": "Añadir favorito",
    "Phrase (optional)": "Frase (opcional)",
    "Shortcut": "Atajo",
    "Click and press the keys": "Haz clic y pulsa las teclas",
    "The recognizer doesn't know: {words}. Phrases with those words won't work; try other words.":
        "El reconocedor no conoce: {words}. Las frases con esas palabras no funcionarán; prueba con otras.",
    "That shortcut can't be used: {k}": "Ese atajo no se puede usar: {k}",
    "Effect sounds": "Sonidos de los efectos",
    "Volume": "Volumen",
    "Listen": "Escuchar",
    "This prank is silent, so it looks real.": "Esta broma no suena, para que parezca real.",
    "Could not play the sound: {e}": "No se pudo reproducir el sonido: {e}",
    "Sounds in the call": "Sonidos en la llamada",
    "Only you hear them": "Solo los oyes tú",
    "The call hears them too: in your call, choose the cable's output (for example «CABLE Output») as the microphone. "
    "Your voice goes through Ghosted: keep it open and the camera on.":
        "La llamada también los oye: en tu llamada, elige la salida del cable (por ejemplo «CABLE Output») como micrófono. "
        "Tu voz pasa por Ghosted: déjalo abierto y con la cámara encendida.",
    "For the call to hear them you need a virtual audio cable, like VB-CABLE (free). Install it and restart Ghosted.":
        "Para que los oiga la llamada necesitas un cable de audio virtual, como VB-CABLE (gratis). Instálalo y reinicia Ghosted.",
    "To make the call hear them, choose your virtual audio cable.":
        "Para que los oiga la llamada, elige tu cable de audio virtual.",
    "Get a virtual audio cable": "Conseguir un cable de audio virtual",
    "Could not send the sound to the call: {e}": "No se pudo enviar el sonido a la llamada: {e}",
    "Record clip": "Grabar clip",
    "Stop recording": "Detener grabación",
    "Record what the call sees, without sound. Press again to stop.":
        "Graba lo que ve la llamada, sin sonido. Pulsa otra vez para detener.",
    "Recording…": "Grabando…",
    "Saving clip…": "Guardando clip…",
    "Clip saved ({s:.0f} s): {name}": "Clip guardado ({s:.0f} s): {name}",
    "Could not save the clip: {e}": "No se pudo guardar el clip: {e}",
    "Play": "Reproducir",
    "Open folder": "Abrir carpeta",
    "Record your vanish and share it. Only your video is saved, never the call or the sound.":
        "Graba tu desaparición y compártela. Solo se guarda tu video, nunca la llamada ni el sonido.",
    "Format": "Formato",
    "MP4 video (up to {n} s)": "Video MP4 (hasta {n} s)",
    "Animated GIF (up to {n} s)": "GIF animado (hasta {n} s)",
    "Add the «Made with Ghosted» mark": "Añadir la marca «Hecho con Ghosted»",
    "Made with Ghosted": "Hecho con Ghosted",
    "Change folder…": "Cambiar carpeta…",
    "Choose where to save the clips": "Elige dónde guardar los clips",
    "In the background": "En segundo plano",
    "Control Ghosted from its icon next to the clock.": "Controla Ghosted desde su icono junto al reloj.",
    "When closing the window": "Al cerrar la ventana",
    "Ask every time": "Preguntar siempre",
    "Keep running in the background": "Seguir en segundo plano",
    "Quit Ghosted": "Salir de Ghosted",
    "Start with the system": "Iniciar con el sistema",
    "It starts hidden, with the camera and the microphone off. The camera turns on by itself when a call opens "
    "«Ghosted Camera», and off when the call ends.":
        "Arranca oculto, con la cámara y el micrófono apagados. La cámara se enciende sola cuando una llamada abre "
        "«Ghosted Camera» y se apaga cuando termina.",
    "It starts hidden, with the camera and the microphone off. Turn the camera on from the icon.":
        "Arranca oculto, con la cámara y el micrófono apagados. Enciende la cámara desde el icono.",
    "Could not change the startup setting: {e}": "No se pudo cambiar el inicio con el sistema: {e}",
    "Setup guide": "Guía",
    "Camera and microphone off": "Cámara y micrófono apagados",
    "Close Ghosted?": "¿Cerrar Ghosted?",
    "Ghosted can keep running next to the clock, so your phrases and shortcuts still work. "
    "If you quit, the call stops receiving your video.":
        "Ghosted puede seguir junto al reloj, para que tus frases y atajos sigan funcionando. "
        "Si sales, la llamada deja de recibir tu video.",
    "Cancel": "Cancelar",
    "Remember my choice": "Recordar mi elección",
    "Ghosted is still running": "Ghosted sigue activo",
    "Your camera is on. Right-click this icon to vanish, turn the camera off or quit.":
        "Tu cámara está encendida. Haz clic derecho en este icono para esfumarte, apagar la cámara o salir.",
    "Your camera is off. Right-click this icon to turn it on or quit.":
        "Tu cámara está apagada. Haz clic derecho en este icono para encenderla o salir.",
    "Camera on": "Cámara encendida",
    "A call opened «Ghosted Camera».": "Una llamada abrió «Ghosted Camera».",
})

# Palette
BG = "#0b0c10"
SURFACE = "#13151b"
SURFACE2 = "#1a1d25"
BORDER = "#252935"
TEXT = "#e7e9f0"
MUTED = "#8b91a3"
VIOLET = brand.VIOLET
CYAN = brand.CYAN
GRAD = f"qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {VIOLET}, stop:1 {CYAN})"

STYLE = f"""
* {{ font-family: 'Segoe UI Variable Text', 'Segoe UI', 'Ubuntu', 'Cantarell', sans-serif; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QWidget#root, QDialog {{ background: {BG}; }}
QScrollArea, QScrollArea > QWidget > QWidget, QStackedWidget {{ background: transparent; border: none; }}
QFrame#panel {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 16px; }}
QFrame#bar {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame#updateBar {{ background: rgba(139, 92, 246, 38); border: 1px solid rgba(139, 92, 246, 128); border-radius: 12px; }}
QFrame#updateBar QLabel {{ background: transparent; }}
QLabel#appName {{ font-size: 15pt; font-weight: 700; }}
QLabel#tagline {{ color: {MUTED}; font-size: 9pt; }}
QLabel#section {{ color: {TEXT}; font-size: 10.5pt; font-weight: 600; }}
QLabel#group {{ color: {MUTED}; font-size: 8.5pt; font-weight: 700; letter-spacing: 1px; padding-top: 4px; }}
QLabel#muted {{ color: {MUTED}; font-size: 9pt; }}
QLabel#field {{ color: {MUTED}; font-size: 9pt; }}
QLabel#value {{ color: {TEXT}; font-size: 9pt; font-weight: 600; }}
QLabel#heard {{ color: #c9cde0; font-style: italic; }}
QLabel#kbd {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-bottom: 2px solid #30354a; border-radius: 6px;
              padding: 2px 7px; font-size: 8.5pt; font-weight: 600; color: #c9cde0; }}
QLabel#chip {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 13px; padding: 4px 12px; color: {MUTED}; font-size: 9pt; }}
QLabel#chip[on="true"] {{ color: {TEXT}; border-color: #3b3270; }}
QLabel#desc {{ color: #b8bdd0; font-size: 9pt; background: {SURFACE2}; border-radius: 10px; padding: 9px 12px; }}
QLabel a {{ color: {CYAN}; }}
QComboBox, QLineEdit {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 9px; padding: 7px 10px; }}
QComboBox:hover, QLineEdit:hover {{ border-color: #363b4d; }}
QComboBox:focus, QLineEdit:focus {{ border-color: {VIOLET}; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url({ASSETS}/chevron.svg); width: 12px; height: 12px; }}
QComboBox:disabled, QLineEdit:disabled {{ color: #565b6d; }}
QComboBox QAbstractItemView {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 4px;
                               selection-background-color: #2a2350; outline: none; }}
QComboBox#compact {{ padding: 4px 8px; border-radius: 13px; font-size: 9pt; }}
QPushButton {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 10px; padding: 8px 14px; font-weight: 600; }}
QPushButton:hover {{ background: #20242e; border-color: #363b4d; }}
QPushButton:pressed {{ background: #171a21; }}
QPushButton:disabled {{ color: #565b6d; background: #15171d; border-color: #1f222b; }}
QPushButton#primary {{ background: {GRAD}; color: white; border: none; font-size: 11pt; font-weight: 700; padding: 13px 22px; border-radius: 12px; }}
QPushButton#primary:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #9d74ff, stop:1 #4fe0f5); }}
QPushButton#primary:disabled {{ background: #221f35; color: #5f5a80; }}
QPushButton#secondary {{ font-size: 11pt; padding: 13px 22px; border-radius: 12px; }}
QPushButton#ghost {{ background: transparent; border: none; color: {MUTED}; padding: 4px 8px; }}
QPushButton#ghost:hover {{ color: {TEXT}; }}
QPushButton#chipBtn {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 13px; padding: 4px 12px; color: {MUTED}; font-size: 9pt; font-weight: 600; }}
QPushButton#chipBtn:hover {{ color: {TEXT}; border-color: #363b4d; }}
QPushButton#seg {{ background: transparent; border: none; border-radius: 9px; padding: 7px 2px; color: {MUTED}; font-weight: 600; font-size: 9.5pt; }}
QPushButton#seg:hover {{ color: {TEXT}; }}
QPushButton#seg:checked {{ background: {SURFACE2}; color: {TEXT}; }}
QPushButton#link {{ background: transparent; border: none; color: {CYAN}; padding: 2px 0; text-align: left; font-weight: 600; }}
QPushButton#link:hover {{ color: white; }}
QFrame#segbar {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 12px; }}
QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {GRAD}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: white; width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; }}
QSlider::sub-page:horizontal:disabled {{ background: #34384a; }}
QProgressBar {{ background: {SURFACE2}; border: none; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {GRAD}; border-radius: 3px; }}
QLabel#bgThumb {{ background: {SURFACE2}; border: 1px dashed #363b4d; border-radius: 10px; color: {MUTED}; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2a2e3b; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #3a3f50; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QPushButton#rec {{ font-size: 10pt; padding: 13px 16px; border-radius: 12px; }}
QPushButton#rec[on="true"] {{ background: rgba(248, 113, 113, 46); border-color: #f87171; }}
QMenu {{ background: {SURFACE2}; border: 1px solid {BORDER}; padding: 6px; }}
QMenu::item {{ padding: 7px 26px 7px 22px; border-radius: 6px; }}
QMenu::item:selected {{ background: #2a2350; }}
QMenu::item:disabled {{ color: #565b6d; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 5px 8px; }}
QToolTip {{ background: {SURFACE2}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px; border-radius: 6px; }}
"""

STATE_UI = {
    "live": ("LIVE", QColor("#34d399")),
    "vanishing": ("VANISHING", QColor("#b49bff")),
    "gone": ("OFF CAMERA", QColor("#fbbf24")),
    "returning": ("COMING BACK", QColor(CYAN)),
    "capturing": ("CAPTURING BACKGROUND", QColor("#60a5fa")),
}
LEVEL_COLOR = {"info": MUTED, "ok": "#34d399", "warn": "#fbbf24", "error": "#f87171"}

# Short names for the thumbnails and a description of each effect (English; translated below).
FX_SHORT = {
    "matrix": "Matrix", "portal": "Portal", "dust": "Golden dust", "beam": "Teleport", "smoke": "Ninja smoke",
    "glitch": "Glitch", "milk": "Milk carton", "bag": "Paper bag", "gameover": "Game Over", "blocks": "Falling blocks",
    "eliminated": "Eliminated", "blockbreak": "Block break", "ufo": "UFO", "flash": "Flash", "cloak": "Camouflage",
    "timetrail": "Fire trail", "burn": "Burning photo", "freeze": "Frozen", "cartoon": "Cartoon escape",
    "lag": "Internet dropped", "vhs": "VHS rewind", "loop": "Security loop", "awkward": "Worst face",
    "camoff": "Camera off", "clones": "Clones", "tiny": "Tiny", "random": "Random",
}
FX_DESC = {
    "matrix": "You disintegrate into green ones and zeros that fall like code rain.",
    "portal": "A purple electric ring opens and the vortex swallows you in a spiral.",
    "dust": "You crumble into shiny golden dust carried away by the wind.",
    "beam": "A cyan beam dematerializes you among sparkles.",
    "smoke": "A burst of smoke: when it clears, you're gone.",
    "glitch": "Signal failure with cuts and RGB split, and you disappear.",
    "milk": "You shrink and a «MISSING» milk carton with your face takes your place. It vanishes when you return.",
    "bag": "A cloud of smoke and a «Be right back» paper bag is left on your chair.",
    "gameover": "You pixelate into 8-bit blocks that collapse. «GAME OVER» and a «CONTINUE?» countdown.",
    "blocks": "You turn into colored blocks and the lines clear one by one, like the classic puzzle game.",
    "eliminated": "Impact, you shatter into shards and a «You were eliminated» notice appears. You respawn as a hologram.",
    "blockbreak": "You crack like a stone block and burst into little cubes.",
    "ufo": "A flying saucer comes down, its beam lifts you up and it zooms away.",
    "flash": "A blinding flash and, when it clears, you're no longer there.",
    "cloak": "You turn invisible, leaving only a shimmering distortion of the background.",
    "timetrail": "Electric sparks, a flash, and you shoot off leaving two lines of fire.",
    "burn": "Your silhouette burns from the edges with glowing embers, like an old photo.",
    "freeze": "Ice covers you from the bottom up, cracks, and you shatter into crystals.",
    "cartoon": "You squash, stretch and zoom off sideways, leaving a dust cloud shaped like you.",
    "lag": "You freeze, the image pixelates, a loading spinner shows… and when it's back, you're gone. Looks real.",
    "vhs": "Tape interference and you rewind out of the shot in jerky fast reverse.",
    "loop": "The last seconds of you play on a seamless loop: leave and the call still sees you there, "
            "nodding along. Stay in the shot a few seconds before using it.",
    "awkward": "The image freezes on your most awkward face of the last seconds (mid-blink or mid-word), "
               "then you're gone as if the connection dropped.",
    "camoff": "A «Camera battery low» notice, a flicker, and your camera turns off. A clean way out.",
    "clones": "You split into three copies of yourself that copy your moves and run off in different directions.",
    "tiny": "You shrink to the size of an ant, keep talking for a moment, and hop out of the shot.",
    "random": "A different effect every time. With «Automatic» background, the scenery changes with it.",
}
i18n.register({
    "Golden dust": "Polvo dorado", "Teleport": "Teletransporte", "Ninja smoke": "Humo ninja", "Milk carton": "Cartón de leche",
    "Paper bag": "Bolsa de papel", "Falling blocks": "Bloques que caen", "Eliminated": "Eliminado", "Block break": "Bloque roto",
    "UFO": "OVNI", "Flash": "Destello", "Camouflage": "Camuflaje", "Fire trail": "Estela de fuego", "Burning photo": "Foto quemada",
    "Frozen": "Congelado", "Cartoon escape": "Huida animada", "Internet dropped": "Se cayó el internet", "VHS rewind": "Rebobinado VHS",
    FX_DESC["matrix"]: "Te desintegras en unos y ceros verdes que caen como lluvia de código.",
    FX_DESC["portal"]: "Se abre un aro eléctrico morado y el vórtice te absorbe en espiral.",
    FX_DESC["dust"]: "Te deshaces en polvo dorado brillante que se lleva el viento.",
    FX_DESC["beam"]: "Un rayo cian te desmaterializa entre destellos.",
    FX_DESC["smoke"]: "Estallido de humo: cuando se disipa, ya no estás.",
    FX_DESC["glitch"]: "Fallo de señal con cortes y RGB, y desapareces.",
    FX_DESC["milk"]: "Te encoges y en tu lugar queda un cartón de leche «SE BUSCA» con tu cara. Al volver, desaparece.",
    FX_DESC["bag"]: "Nube de humo y en tu silla queda una bolsa de papel «Vuelvo enseguida».",
    FX_DESC["gameover"]: "Te pixelas en bloques de 8 bits que se derrumban. «GAME OVER» y cuenta atrás «¿CONTINUAR?».",
    FX_DESC["blocks"]: "Te conviertes en bloques de colores y las líneas se borran una a una, como el clásico de puzles.",
    FX_DESC["eliminated"]: "Impacto, te rompes en esquirlas y aparece «Has sido eliminado». Reapareces como holograma.",
    FX_DESC["blockbreak"]: "Te agrietas como un bloque de piedra y saltas en cubitos.",
    FX_DESC["ufo"]: "Baja un platillo volador, su rayo te eleva y se va a toda velocidad.",
    FX_DESC["flash"]: "Un destello cegador y, cuando se aclara, ya no estás.",
    FX_DESC["cloak"]: "Te vuelves invisible y solo queda una distorsión brillante del fondo.",
    FX_DESC["timetrail"]: "Chispas eléctricas, un destello y sales disparado dejando dos líneas de fuego.",
    FX_DESC["burn"]: "Tu silueta arde desde los bordes con brasas, como una foto vieja.",
    FX_DESC["freeze"]: "El hielo te cubre de abajo arriba, se agrieta y estallas en cristales.",
    FX_DESC["cartoon"]: "Te encoges, te estiras y sales disparado de lado dejando una nube de polvo con tu forma.",
    FX_DESC["lag"]: "Te congelas, la imagen se pixela, sale el círculo de carga… y cuando vuelve, ya no estás. Parece real.",
    FX_DESC["vhs"]: "Interferencias de cinta y rebobinas fuera del cuadro a tirones.",
    "Security loop": "Bucle de vigilancia", "Worst face": "Peor cara", "Camera off": "Cámara apagada", "Tiny": "Diminuto",
    FX_DESC["loop"]: "Los últimos segundos se repiten en un bucle sin cortes: te vas y en la llamada sigues ahí, "
                     "asintiendo. Quédate unos segundos en cámara antes de usarlo.",
    FX_DESC["awkward"]: "La imagen se congela en tu cara más rara de los últimos segundos (a medio parpadeo o a media "
                        "palabra) y luego desapareces como si se cayera la conexión.",
    FX_DESC["camoff"]: "Aviso de «Batería de la cámara baja», un parpadeo y tu cámara se apaga. Una salida limpia.",
    FX_DESC["clones"]: "Te divides en tres copias de ti que imitan tus movimientos y salen corriendo en direcciones distintas.",
    FX_DESC["tiny"]: "Te encoges hasta el tamaño de una hormiga, sigues hablando un momento y sales dando saltitos.",
    FX_DESC["random"]: "Un efecto distinto cada vez. Con fondo «Automático», el escenario cambia con él.",
})
BG_SHORT = {"real": "Real", "blur": "Blurred", "auto": "Automatic", "image": "Your image"}


def _short_bg(key: str, name: str) -> str:
    return tr(BG_SHORT[key]) if key in BG_SHORT else tr(name).split(" · ")[0]


def _rgba(hex_color: str, alpha: int) -> str:
    c = QColor(hex_color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha})"


def open_url(url: str) -> None:
    QDesktopServices.openUrl(QUrl(url))


def open_path(path: str) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


# ====================================================================== widgets
class Bridge(QObject):
    """Passes events from other threads (voice, shortcuts, background generation) to the GUI thread."""

    trigger = Signal(str, str)
    heard = Signal(str)
    error = Signal(str)
    level = Signal(float)
    preset_ready = Signal(str, object)
    update_found = Signal(object, bool)  # Release | None, manual
    update_failed = Signal(str, bool)
    update_progress = Signal(float)
    update_ready = Signal(object)
    clip_done = Signal(str, float, str)  # path, seconds, error
    gesture = Signal(str)
    unknown_words = Signal(object)


class NoWheel(QObject):
    """The mouse wheel scrolls the panel; it never changes selectors or sliders."""

    def eventFilter(self, obj, ev) -> bool:  # noqa: N802
        if ev.type() == QEvent.Type.Wheel:
            w = obj.parentWidget()
            while w is not None and not isinstance(w, QAbstractScrollArea):
                w = w.parentWidget()
            if w is not None:
                QApplication.sendEvent(w.verticalScrollBar(), ev)
            return True
        return False


class Toggle(QCheckBox):
    """Animated pill switch."""

    def __init__(self, text: str = "") -> None:
        super().__init__(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pos = 0.0
        self._anim = QVariantAnimation(self, duration=140)
        self._anim.valueChanged.connect(self._set_pos)
        self.toggled.connect(self._animate)

    def _set_pos(self, v) -> None:
        self._pos = float(v)
        self.update()

    def _animate(self, on: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def setChecked(self, on: bool) -> None:  # noqa: N802
        super().setChecked(on)
        self._anim.stop()
        self._pos = 1.0 if on else 0.0
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        fm = self.fontMetrics()
        return QSize(46 + fm.horizontalAdvance(self.text()), max(24, fm.height() + 6))

    def hitButton(self, pos) -> bool:  # noqa: N802
        return self.rect().contains(pos)

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        h = self.height()
        track = QRectF(0, (h - 20) / 2, 36, 20)
        en = self.isEnabled()
        if self._pos > 0:
            g = QLinearGradient(track.topLeft(), track.topRight())
            g.setColorAt(0, QColor(VIOLET))
            g.setColorAt(1, QColor(CYAN))
            p.setOpacity(self._pos * (1.0 if en else 0.35))
            p.setBrush(QBrush(g))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(track, 10, 10)
            p.setOpacity(1.0)
        if self._pos < 1:
            p.setOpacity(1.0 - self._pos)
            p.setBrush(QColor(SURFACE2))
            p.setPen(QPen(QColor("#3a3f50"), 1))
            p.drawRoundedRect(track.adjusted(0.5, 0.5, -0.5, -0.5), 9.5, 9.5)
            p.setOpacity(1.0)
        knob = QRectF(0, 0, 14, 14)
        knob.moveCenter(QPointF(track.left() + 10 + 16 * self._pos, track.center().y()))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("white") if en else QColor("#6b7080"))
        p.drawEllipse(knob)
        p.setPen(QColor(TEXT if en else "#5d6273"))
        p.drawText(QRectF(46, 0, self.width() - 46, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())


class Tile(QAbstractButton):
    """Selectable thumbnail with a name."""

    W, TH = 112, 63

    def __init__(self, key: str, label: str, glyph: str = "") -> None:
        super().__init__()
        self.key = key
        self.label = label
        self.glyph = glyph
        self.img: QImage | None = None
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(self.W, self.TH + 26)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def set_image(self, img: QImage | None) -> None:
        self.img = img
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(2, 2, self.W - 4, self.TH - 4)
        path = QPainterPath()
        path.addRoundedRect(r, 9, 9)
        if self.img is not None:
            p.save()
            p.setClipPath(path)
            iw, ih = self.img.width(), self.img.height()
            s = max(r.width() / iw, r.height() / ih)
            src = QRectF(0, 0, r.width() / s, r.height() / s)
            src.moveCenter(QPointF(iw / 2, ih / 2))
            p.drawImage(r, self.img, src)
            p.restore()
        else:
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, QColor("#1f2230"))
            g.setColorAt(1, QColor("#151720"))
            p.fillPath(path, QBrush(g))
            if self.glyph:
                f = QFont("Segoe UI", 18)
                f.setWeight(QFont.Weight.Light)
                p.setFont(f)
                p.setPen(QColor(MUTED))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.glyph)
        if self.isChecked():
            g = QLinearGradient(r.topLeft(), r.topRight())
            g.setColorAt(0, QColor(VIOLET))
            g.setColorAt(1, QColor(CYAN))
            p.setPen(QPen(QBrush(g), 2.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(-0.5, -0.5, 0.5, 0.5), 9.5, 9.5)
        elif self.underMouse():
            p.setPen(QPen(QColor(255, 255, 255, 90), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, 9, 9)
        else:
            p.setPen(QPen(QColor(255, 255, 255, 18), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, 9, 9)
        f = QFont("Segoe UI", 8)
        if self.isChecked():
            f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(TEXT if self.isChecked() else MUTED))
        text = p.fontMetrics().elidedText(self.label, Qt.TextElideMode.ElideRight, self.W - 4)
        p.drawText(QRectF(0, self.TH, self.W, 24), Qt.AlignmentFlag.AlignCenter, text)


class TileGrid(QWidget):
    """Grid of exclusive thumbnails. An item with key None is a group title."""

    changed = Signal(str)

    def __init__(self, items: list[tuple[str | None, str, str]], cols: int = 3) -> None:
        super().__init__()
        self.tiles: dict[str, Tile] = {}
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        lay = QGridLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setHorizontalSpacing(6)
        lay.setVerticalSpacing(4)
        row, col = 0, 0
        for key, label, glyph in items:
            if key is None:
                if col:
                    row, col = row + 1, 0
                lay.addWidget(QLabel(label.upper(), objectName="group"), row, 0, 1, cols)
                row += 1
                continue
            t = Tile(key, label, glyph)
            self.tiles[key] = t
            self.group.addButton(t)
            lay.addWidget(t, row, col)
            t.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            col += 1
            if col == cols:
                row, col = row + 1, 0

    def value(self) -> str:
        b = self.group.checkedButton()
        return b.key if b is not None else ""

    def set_value(self, key: str) -> None:
        t = self.tiles.get(key) or next(iter(self.tiles.values()))
        t.setChecked(True)


class FlowLayout(QLayout):
    """Lays out widgets in rows that wrap to the available width."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 6) -> None:
        super().__init__(parent)
        self._items: list = []
        self._sp = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i: int):  # noqa: N802
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i: int):  # noqa: N802
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, w: int) -> int:  # noqa: N802
        return self._do_layout(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        return s

    def _do_layout(self, rect, test: bool) -> int:
        x, y, line_h = rect.x(), rect.y(), 0
        for it in self._items:
            if it.widget() is not None and it.widget().isHidden():
                continue
            hint = it.sizeHint()
            w = min(hint.width(), rect.width())
            if x + w > rect.right() + 1 and line_h > 0:
                x, y, line_h = rect.x(), y + line_h + self._sp, 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), QSize(w, hint.height())))
            x += w + self._sp
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y()


class PhrasePill(QFrame):
    removed = Signal(str)

    def __init__(self, text: str, accent: str) -> None:
        super().__init__(objectName="pill")
        self.text = text
        self.setStyleSheet(
            f"QFrame#pill {{ background: {_rgba(accent, 0x22)}; border: 1px solid {_rgba(accent, 0x66)}; border-radius: 14px; }}"
            f"QFrame#pill:hover {{ border-color: {accent}; }}"
        )
        h = QHBoxLayout(self)
        h.setContentsMargins(11, 3, 4, 3)
        h.setSpacing(2)
        lbl = QLabel(text)
        lbl.setStyleSheet("background: transparent; border: none; font-size: 9pt;")
        x = QPushButton("✕")
        x.setCursor(Qt.CursorShape.PointingHandCursor)
        x.setToolTip(tr("Remove"))
        x.setFixedSize(20, 20)
        x.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; border-radius: 10px; padding: 0; color: {MUTED}; font-size: 8pt; }}"
            f"QPushButton:hover {{ background: {_rgba(accent, 0x55)}; color: white; }}"
        )
        x.clicked.connect(lambda: self.removed.emit(self.text))
        h.addWidget(lbl)
        h.addWidget(x)


class PhraseBox(QFrame):
    """List of phrases as pills: added with Enter and removed with ✕."""

    changed = Signal()

    def __init__(self, phrases: list[str], accent: str, placeholder: str) -> None:
        super().__init__(objectName="phraseBox")
        self.accent = accent
        self._phrases: list[str] = []
        self.setStyleSheet(f"QFrame#phraseBox {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 12px; }}")
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(8)
        self.pills = QWidget()
        self.pills.setStyleSheet("background: transparent;")
        self.flow = FlowLayout(self.pills)
        self.empty = QLabel(tr("No phrases: add at least one."), objectName="muted")
        v.addWidget(self.pills)
        v.addWidget(self.empty)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.input = QLineEdit()
        self.input.setPlaceholderText(placeholder)
        self.input.setStyleSheet(f"QLineEdit {{ background: {BG}; }}")
        self.input.returnPressed.connect(self._add_from_input)
        add = QPushButton("+")
        add.setToolTip(tr("Add"))
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        add.setFixedSize(34, 34)
        add.setStyleSheet(
            f"QPushButton {{ background: {_rgba(accent, 0x33)}; border: 1px solid {_rgba(accent, 0x77)}; border-radius: 9px; padding: 0;"
            f" font-size: 14pt; font-weight: 400; color: white; }} QPushButton:hover {{ background: {_rgba(accent, 0x66)}; }}"
        )
        add.clicked.connect(self._add_from_input)
        row.addWidget(self.input, 1)
        row.addWidget(add)
        v.addLayout(row)
        self.set_phrases(phrases, emit=False)

    def phrases(self) -> list[str]:
        return list(self._phrases)

    def set_phrases(self, phrases: list[str], emit: bool = False) -> None:
        while self.flow.count():
            it = self.flow.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()
        self._phrases = []
        for p in phrases:
            self._add(p, emit=False)
        self._refresh()
        if emit:
            self.changed.emit()

    def _add_from_input(self) -> None:
        added = False
        for part in self.input.text().split(","):  # pasting several separated by commas is allowed
            added |= self._add(part, emit=False)
        self.input.clear()
        if added:
            self._refresh()
            self.changed.emit()

    def _add(self, text: str, emit: bool = True) -> bool:
        text = " ".join(text.strip().split())
        if not text or text.lower() in (p.lower() for p in self._phrases):
            return False
        self._phrases.append(text)
        pill = PhrasePill(text, self.accent)
        pill.removed.connect(self._remove)
        self.flow.addWidget(pill)
        if emit:
            self._refresh()
            self.changed.emit()
        return True

    def _remove(self, text: str) -> None:
        if text not in self._phrases:
            return
        self._phrases.remove(text)
        for i in range(self.flow.count()):
            w = self.flow.itemAt(i).widget()
            if isinstance(w, PhrasePill) and w.text == text:
                self.flow.takeAt(i)
                w.deleteLater()
                break
        self._refresh()
        self.changed.emit()

    def _refresh(self) -> None:
        self.empty.setVisible(not self._phrases)
        self.pills.setVisible(bool(self._phrases))
        self.pills.updateGeometry()
        self.flow.invalidate()


def clock_icon() -> QIcon:
    pm = QPixmap(40, 40)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(TEXT), 3.4)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawEllipse(QPointF(20, 23), 13, 13)
    p.drawLine(QPointF(20, 23), QPointF(20, 15.5))
    p.drawLine(QPointF(20, 23), QPointF(25, 25.5))
    p.drawLine(QPointF(16, 4), QPointF(24, 4))
    p.end()
    return QIcon(pm)


def key_name(combo: str) -> str:
    """Qt shortcut text ("Ctrl+PgUp") → the names the keyboard library uses ("ctrl+page up")."""
    names = {"pgup": "page up", "pgdown": "page down", "del": "delete", "ins": "insert", "meta": "windows", "return": "enter"}
    parts = combo.lower().replace("++", "+plus").split("+")
    return "+".join(names.get(p, p) for p in parts)


class FavoriteRow(QFrame):
    changed = Signal()
    removed = Signal(object)

    def __init__(self, item: dict) -> None:
        super().__init__(objectName="favRow")
        self.setStyleSheet(f"QFrame#favRow {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 12px; }}")
        self.effect = QComboBox()
        for _cat, keys in effects.CATEGORIES:
            for k in keys:
                self.effect.addItem(tr(FX_SHORT.get(k, k)), k)
        self.effect.setCurrentIndex(max(0, self.effect.findData(item.get("effect"))))
        self.phrase = QLineEdit(item.get("phrase", ""))
        self.phrase.setPlaceholderText(tr("Phrase (optional)"))
        self.keys = QKeySequenceEdit(QKeySequence(item.get("hotkey", "")))
        self.keys.setMaximumSequenceLength(1)
        self.keys.setClearButtonEnabled(True)
        self.keys.setToolTip(tr("Click and press the keys"))
        edit = self.keys.findChild(QLineEdit)
        if edit is not None:
            edit.setPlaceholderText(tr("Shortcut"))
        for w in (self.effect, self.phrase, self.keys):
            w.setStyleSheet(f"QComboBox, QLineEdit {{ background: {BG}; }}")
        rm = QPushButton("✕", objectName="ghost")
        rm.setCursor(Qt.CursorShape.PointingHandCursor)
        rm.setToolTip(tr("Remove"))
        rm.setFixedWidth(30)
        g = QGridLayout(self)
        g.setContentsMargins(10, 10, 6, 10)
        g.setSpacing(6)
        g.addWidget(self.effect, 0, 0)
        g.addWidget(self.keys, 0, 1)
        g.addWidget(rm, 0, 2)
        g.addWidget(self.phrase, 1, 0, 1, 2)
        g.setColumnStretch(0, 1)
        g.setColumnStretch(1, 1)
        self.effect.currentIndexChanged.connect(self.changed)
        self.phrase.editingFinished.connect(self.changed)
        self.keys.editingFinished.connect(self.changed)
        rm.clicked.connect(lambda: self.removed.emit(self))

    def item(self) -> dict:
        return {
            "effect": self.effect.currentData(),
            "phrase": " ".join(self.phrase.text().split()),
            "hotkey": self.keys.keySequence().toString(QKeySequence.SequenceFormat.PortableText),
        }


class FavoritesBox(QWidget):
    """List of favorites: effect + phrase and/or shortcut."""

    changed = Signal()

    def __init__(self, items: list[dict]) -> None:
        super().__init__()
        self.rows: list[FavoriteRow] = []
        self._last: list[dict] = []
        self._nowheel = NoWheel(self)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(8)
        add = QPushButton("+  " + tr("Add a favorite"))
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        add.clicked.connect(self._new)
        self.box.addWidget(add)
        for it in items:
            if isinstance(it, dict) and it.get("effect") in effects.EFFECTS:
                self._add(it)
        self._last = self.items()

    def _new(self) -> None:
        used = {r.effect.currentData() for r in self.rows}
        self._add({"effect": next((k for k in ("ufo", "freeze", "portal", *effects.EFFECTS) if k not in used), "ufo")})
        self.rows[-1].phrase.setFocus()
        self._emit()

    def _add(self, item: dict) -> None:
        row = FavoriteRow(item)
        row.effect.installEventFilter(self._nowheel)
        row.effect.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        row.changed.connect(self._emit)
        row.removed.connect(self._remove)
        self.rows.append(row)
        self.box.insertWidget(self.box.count() - 1, row)

    def _remove(self, row: FavoriteRow) -> None:
        self.rows.remove(row)
        self.box.removeWidget(row)
        row.hide()
        row.deleteLater()
        self._emit()

    def _emit(self) -> None:
        now = self.items()
        if now != self._last:  # losing the focus without changes must not restart the voice
            self._last = now
            self.changed.emit()

    def items(self) -> list[dict]:
        return [r.item() for r in self.rows]


class Preview(QWidget):
    """Preview with rounded corners, state indicator and countdown."""

    def __init__(self) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(560, 315)
        self.img: QImage | None = None
        self.state = "live"
        self.fps = 0.0
        self.count = -1.0
        self.zoom = 1.0
        self.placeholder = tr("Starting camera…")

    def set_frame(self, img: QImage) -> None:
        self.img = img
        self.update()

    def _pill(self, p: QPainter, rect: QRectF, alpha: int = 170) -> None:
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.setBrush(QColor(10, 11, 16, alpha))
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect())
        if self.img is None:
            path = QPainterPath()
            ph = QRectF(0, 0, r.width(), r.width() * 9 / 16)
            if ph.height() > r.height():
                ph = QRectF(0, 0, r.height() * 16 / 9, r.height())
            ph.moveCenter(r.center())
            path.addRoundedRect(ph, 16, 16)
            p.fillPath(path, QColor("#0f1117"))
            logo = brand.logo_pixmap(72)
            p.setOpacity(0.5)
            p.drawPixmap(int(ph.center().x() - 36), int(ph.center().y() - 56), logo)
            p.setOpacity(1)
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(ph.left(), ph.center().y() + 26, ph.width(), 30), Qt.AlignmentFlag.AlignCenter, self.placeholder)
            return
        iw, ih = self.img.width(), self.img.height()
        s = min(r.width() / iw, r.height() / ih)
        tr_ = QRectF(0, 0, iw * s, ih * s)
        tr_.moveCenter(r.center())
        path = QPainterPath()
        path.addRoundedRect(tr_, 16, 16)
        p.setClipPath(path)
        p.drawImage(tr_, self.img)
        p.setClipping(False)

        # State indicator.
        label, color = STATE_UI.get(self.state, STATE_UI["live"])
        label = tr(label)
        f = QFont("Segoe UI")
        f.setPointSizeF(8.5)
        f.setBold(True)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.2)
        p.setFont(f)
        tw = p.fontMetrics().horizontalAdvance(label)
        pill = QRectF(tr_.left() + 16, tr_.top() + 16, tw + 40, 30)
        self._pill(p, pill)
        p.setPen(Qt.PenStyle.NoPen)
        glow = QColor(color)
        glow.setAlpha(70)
        p.setBrush(glow)
        p.drawEllipse(QRectF(pill.left() + 10, pill.center().y() - 7, 14, 14))
        p.setBrush(color)
        p.drawEllipse(QRectF(pill.left() + 13, pill.center().y() - 4, 8, 8))
        p.setPen(color)
        p.drawText(pill.adjusted(30, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)

        # Zoom · FPS.
        p.setFont(QFont("Consolas", 8))
        info = f"{self.zoom:.1f}×  ·  {self.fps:4.1f} fps"
        iw2 = p.fontMetrics().horizontalAdvance(info) + 26
        fr = QRectF(tr_.right() - 16 - iw2, tr_.top() + 16, iw2, 30)
        self._pill(p, fr, 140)
        p.setPen(QColor("#b8bdd0"))
        p.drawText(fr, Qt.AlignmentFlag.AlignCenter, info)

        # Background capture countdown.
        if self.count >= 0:
            p.setClipPath(path)
            p.fillRect(tr_, QColor(5, 6, 10, 130))
            p.setClipping(False)
            c = tr_.center()
            circ = QRectF(0, 0, 150, 150)
            circ.moveCenter(c)
            p.setBrush(QColor(10, 11, 16, 210))
            g = QLinearGradient(circ.topLeft(), circ.bottomRight())
            g.setColorAt(0, QColor(VIOLET))
            g.setColorAt(1, QColor(CYAN))
            p.setPen(QPen(QBrush(g), 4))
            p.drawEllipse(circ)
            fb = QFont("Segoe UI", 44)
            fb.setBold(True)
            p.setFont(fb)
            p.setPen(QColor("#ffffff"))
            n = f"{int(self.count) + 1}" if self.count > 0 else "•"
            p.drawText(circ, Qt.AlignmentFlag.AlignCenter, n)
            p.setFont(QFont("Segoe UI", 12))
            msg = tr("Step out of the shot") if self.count > 0 else tr("Capturing… stay out")
            p.drawText(QRectF(tr_.left(), circ.bottom() + 12, tr_.width(), 30), Qt.AlignmentFlag.AlignCenter, msg)


# ====================================================================== layout helpers
def section(title: str, hint: str = "") -> QWidget:
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 4, 0, 0)
    v.setSpacing(2)
    v.addWidget(QLabel(title, objectName="section"))
    if hint:
        h = QLabel(hint, objectName="muted")
        h.setWordWrap(True)
        v.addWidget(h)
    return w


def field(label: str, widget: QWidget) -> QVBoxLayout:
    v = QVBoxLayout()
    v.setSpacing(5)
    v.addWidget(QLabel(label, objectName="field"))
    v.addWidget(widget)
    return v


def slider_row(label: str, slider: QSlider, value: QLabel) -> QHBoxLayout:
    h = QHBoxLayout()
    h.setSpacing(10)
    lbl = QLabel(label, objectName="field")
    lbl.setFixedWidth(76)
    value.setObjectName("value")
    value.setFixedWidth(40)
    value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    h.addWidget(lbl)
    h.addWidget(slider, 1)
    h.addWidget(value)
    return h


def page() -> tuple[QScrollArea, QVBoxLayout]:
    inner = QWidget()
    v = QVBoxLayout(inner)
    v.setContentsMargins(18, 16, 14, 18)
    v.setSpacing(12)
    sc = QScrollArea()
    sc.setWidget(inner)
    sc.setWidgetResizable(True)
    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    return sc, v


def kbd(text: str) -> QLabel:
    return QLabel(text, objectName="kbd")


def mosaic(imgs: list[QImage], w: int = 320, h: int = 180) -> QImage:
    """Thumbnail made of diagonal stripes from several images."""
    out = QImage(w, h, QImage.Format.Format_RGB32)
    out.fill(QColor(SURFACE2))
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    n = len(imgs)
    step = (w + h * 0.5) / n
    for i, img in enumerate(imgs):
        x0 = -h * 0.25 + i * step
        path = QPainterPath()
        path.moveTo(x0 + h * 0.25, 0)
        path.lineTo(x0 + h * 0.25 + step + 1, 0)
        path.lineTo(x0 - h * 0.25 + step + 1, h)
        path.lineTo(x0 - h * 0.25, h)
        path.closeSubpath()
        p.setClipPath(path)
        p.drawImage(QRectF(0, 0, w, h), img)
    p.end()
    return out


def prank_thumb(kind: str, w: int = 320, h: int = 180) -> QImage:
    """Thumbnails for the pranks that use the real room (drawn with QPainter, no Unicode symbols)."""
    img = QImage(w, h, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    g = QLinearGradient(0, 0, w, h)
    g.setColorAt(0, QColor("#2a2f3d"))
    g.setColorAt(1, QColor("#191c25"))
    p.fillRect(0, 0, w, h, QBrush(g))
    c = QPointF(w / 2, h / 2)
    white = QColor("#e7e9f0")
    if kind == "loop":
        pen = QPen(QColor(CYAN), 9)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(QRectF(c.x() - 42, c.y() - 42, 84, 84), 120 * 16, 290 * 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(CYAN))
        tip = QPointF(c.x() - 21, c.y() - 36)
        p.drawPolygon([tip + QPointF(-14, -12), tip + QPointF(14, -4), tip + QPointF(-4, 16)])
    elif kind == "awkward":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#f2c48d"))
        p.drawEllipse(c, 46, 52)
        pen = QPen(QColor("#3b2a1e"), 5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(c.x() - 24, c.y() - 10), QPointF(c.x() - 8, c.y() - 7))  # half-closed eyes
        p.drawLine(QPointF(c.x() + 8, c.y() - 7), QPointF(c.x() + 24, c.y() - 12))
        p.setBrush(QColor("#5a2a22"))
        p.drawEllipse(QPointF(c.x() + 4, c.y() + 24), 11, 15)  # mouth mid-word
    elif kind == "camoff":
        p.fillRect(0, 0, w, h, QColor("#202124"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#54607a"))
        p.drawEllipse(c, 44, 44)
        p.setBrush(QColor("#b6bed0"))
        p.drawEllipse(QPointF(c.x(), c.y() - 10), 16, 16)
        path = QPainterPath()
        path.addEllipse(c, 43, 43)
        p.setClipPath(path)
        p.drawEllipse(QPointF(c.x(), c.y() + 34), 30, 26)
    p.end()
    return img


def lan_thumb(w: int = 320, h: int = 180) -> QImage:
    """Thumbnail for the "internet dropped" effect: pixelated image with a loading circle."""
    img = QImage(w, h, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    rng = np.random.default_rng(3)
    bs = 20
    for y in range(0, h, bs):
        for x in range(0, w, bs):
            v = int(40 + 40 * rng.random())
            p.fillRect(x, y, bs, bs, QColor(v, v + 4, v + 12))
    p.setPen(QPen(QColor(255, 255, 255, 60), 5))
    p.drawEllipse(QPointF(w / 2, h / 2), 26, 26)
    pen = QPen(QColor("white"), 5)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawArc(QRectF(w / 2 - 26, h / 2 - 26, 52, 52), 90 * 16, -250 * 16)
    p.end()
    return img


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{tr('About')} {brand.APP_NAME}")
        self.setStyleSheet(STYLE)
        self.setFixedWidth(440)
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 26, 28, 22)
        v.setSpacing(6)
        top = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(brand.logo_pixmap(64))
        top.addWidget(logo)
        tv = QVBoxLayout()
        tv.setSpacing(0)
        tv.addWidget(QLabel(brand.APP_NAME, objectName="appName"))
        tv.addWidget(QLabel(tr("Version {v}").format(v=brand.VERSION), objectName="muted"))
        top.addSpacing(10)
        top.addLayout(tv)
        top.addStretch()
        v.addLayout(top)
        v.addSpacing(8)
        tag = QLabel(tr(brand.TAGLINE), objectName="muted")
        v.addWidget(tag)
        v.addSpacing(10)
        v.addWidget(QLabel(tr("Created by"), objectName="field"))
        who = QLabel(brand.AUTHOR, objectName="section")
        v.addWidget(who)
        for label, url in (
            ("GitHub", brand.AUTHOR_GITHUB),
            (tr("Website"), brand.AUTHOR_WEB),
            (tr("Source code"), brand.REPO_URL),
        ):
            b = QPushButton(f"{label}  ·  {url.replace('https://', '')}", objectName="link")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, u=url: open_url(u))
            v.addWidget(b)
        v.addSpacing(10)
        v.addWidget(QLabel(tr("Support"), objectName="field"))
        sup = QPushButton(tr("Report a problem or suggest an idea"), objectName="link")
        sup.setCursor(Qt.CursorShape.PointingHandCursor)
        sup.clicked.connect(lambda: open_url(brand.ISSUES_URL))
        v.addWidget(sup)
        v.addSpacing(10)
        lic = QLabel(tr("Free and open source under the {lic} license.").format(lic=brand.LICENSE), objectName="muted")
        lic.setWordWrap(True)
        v.addWidget(lic)
        v.addSpacing(10)
        v.addWidget(QLabel(tr("Updates"), objectName="field"))
        upd = QHBoxLayout()
        self.auto_upd = Toggle(tr("Check for updates automatically"))
        self.auto_upd.setChecked(parent.cfg.check_updates)
        self.auto_upd.toggled.connect(lambda on: parent._set_auto_updates(on))
        now = QPushButton(tr("Check now"), objectName="chipBtn")
        now.setCursor(Qt.CursorShape.PointingHandCursor)
        now.clicked.connect(lambda: (self.accept(), parent._check_updates(manual=True)))
        upd.addWidget(self.auto_upd, 1)
        upd.addWidget(now)
        v.addLayout(upd)
        v.addSpacing(12)
        close = QPushButton(tr("Close"))
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(close)
        v.addLayout(row)


# ====================================================================== window
_WINDOWS: list["MainWindow"] = []  # the last one is the current window (switching language makes a new one)


def show_current() -> None:
    """Brings the window forward (a second copy of the app was started)."""
    if _WINDOWS:
        _WINDOWS[-1].show_window()


def start(instance: system.SingleInstance, hidden: bool = False) -> None:
    hidden = hidden and QSystemTrayIcon.isSystemTrayAvailable()
    win = MainWindow(instance, camera_off=hidden)
    _WINDOWS.append(win)
    # The session is ending, or the installer is closing us: never ask nor hide.
    QApplication.instance().commitDataRequest.connect(lambda _m: _WINDOWS[-1].end_session())
    if not hidden:
        win.show()
        win.first_run()


class MainWindow(QMainWindow):
    DELAYS = (5, 10, 30, 60)  # seconds, "vanish in…"

    def __init__(self, instance: system.SingleInstance | None = None, camera_off: bool = False) -> None:
        super().__init__()
        self.instance = instance
        self.cfg = Config.load()
        i18n.set_language(self.cfg.language)
        self.setWindowTitle(brand.APP_NAME)
        self.setWindowIcon(brand.app_icon())
        self.setStyleSheet(STYLE)
        self.engine: VideoEngine | None = None
        self.listener: PhraseListener | None = None
        self._shut = False
        self._ending = False  # the session is ending: close without asking
        self._told = False  # "still running" notice shown
        self._cam_off = camera_off  # camera and microphone released
        self._auto_on = False  # a call turned the camera on (it goes off when the call ends)
        self._call_gone = True  # no call was using the camera since it was turned off
        self._call_seen = 0.0
        self._recorder: clips.ClipRecorder | None = None
        self.tray: Tray | None = None
        self.bridge = Bridge()
        self.bridge.clip_done.connect(self._on_clip_done)
        self.bridge.gesture.connect(self._on_gesture)
        self.bridge.unknown_words.connect(self._on_unknown_words)
        self._state = "off"
        self._vanish_at = 0.0  # timers (time.monotonic(), 0 = none)
        self._return_at = 0.0
        self._watcher: GestureWatcher | None = None
        self._player = sounds.Player()
        self._call_bridge: sounds.CallBridge | None = None
        self.bridge.trigger.connect(self._on_trigger)
        self.bridge.heard.connect(lambda t: self.heard.setText(f"«{t}»"))
        self.bridge.error.connect(lambda e: self._log(e, "error"))
        self.bridge.level.connect(lambda v: self.level.setValue(int(v * 100)))
        self.bridge.preset_ready.connect(self._on_preset)
        self._level_decay = QTimer(self, interval=120, timeout=lambda: self.level.setValue(int(self.level.value() * 0.7)))
        self._level_decay.start()
        self._thumbs: dict[str, QImage] = {}
        self._plate_img: QImage | None = None

        # ======================= header
        logo = QLabel()
        logo.setPixmap(brand.logo_pixmap(40))
        logo.setFixedSize(40, 40)
        name = QLabel(brand.APP_NAME, objectName="appName")
        tag = QLabel(tr(brand.TAGLINE), objectName="tagline")
        nv = QVBoxLayout()
        nv.setSpacing(0)
        nv.addWidget(name)
        nv.addWidget(tag)
        self.chip_vcam = QLabel(objectName="chip")
        self.chip_voice = QLabel(objectName="chip")
        self.lang_combo = QComboBox(objectName="compact")
        self.lang_combo.addItem(tr("System language"), "")
        for code, label in i18n.SUPPORTED.items():
            self.lang_combo.addItem(label, code)
        self.lang_combo.setCurrentIndex(max(0, self.lang_combo.findData(self.cfg.language)))
        self.lang_combo.setToolTip(tr("Language"))
        self.lang_combo.currentIndexChanged.connect(self._on_language)
        about = QPushButton(tr("About"), objectName="chipBtn")
        about.setCursor(Qt.CursorShape.PointingHandCursor)
        about.clicked.connect(lambda: AboutDialog(self).exec())
        guide = QPushButton(tr("Setup guide"), objectName="chipBtn")
        guide.setCursor(Qt.CursorShape.PointingHandCursor)
        guide.clicked.connect(self.open_guide)
        self.cam_btn = QPushButton(objectName="chipBtn")
        self.cam_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cam_btn.clicked.connect(self.toggle_camera)
        header = QHBoxLayout()
        header.setSpacing(10)
        header.addWidget(logo)
        header.addLayout(nv)
        header.addStretch()
        for w in (self.chip_voice, self.chip_vcam, self.cam_btn, self.lang_combo, guide, about):
            header.addWidget(w, 0, Qt.AlignmentFlag.AlignVCenter)

        # ======================= left column: preview + actions
        self.preview = Preview()

        self.vanish_btn = QPushButton(tr("Vanish"), objectName="primary")
        self.vanish_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.vanish_btn.clicked.connect(lambda: self._on_trigger("exit", tr("button")))
        self.vanish_btn.setMinimumWidth(200)
        self.timer_btn = QPushButton(objectName="rec")
        self.timer_btn.setIcon(clock_icon())
        self.timer_btn.setIconSize(QSize(20, 20))
        self.timer_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.timer_btn.setMinimumWidth(46)
        self.timer_menu = QMenu(self)
        for secs in self.DELAYS:
            self.timer_menu.addAction(tr("{n} seconds").format(n=secs), lambda s=secs: self.vanish_in(s))
        self.timer_btn.clicked.connect(self._on_timer_btn)
        self.back_btn = QPushButton(tr("Come back"), objectName="secondary")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(lambda: self._on_trigger("return", tr("button")))
        self.back_btn.setMinimumWidth(120)
        self.rec_btn = QPushButton(objectName="rec")
        self.rec_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rec_btn.setToolTip(tr("Record what the call sees, without sound. Press again to stop."))
        self.rec_btn.clicked.connect(self._toggle_clip)
        self.rec_btn.setMinimumWidth(132)

        keys = QGridLayout()
        keys.setHorizontalSpacing(6)
        keys.setVerticalSpacing(6)
        for row, (combo, fkey, what) in enumerate(
            ((self.cfg.hotkey_exit, "F9", tr("vanish")), (self.cfg.hotkey_return, "F10", tr("come back")))
        ):
            keys.addWidget(kbd(combo.title().replace("+", " + ")), row, 0)
            keys.addWidget(QLabel(tr("or"), objectName="muted"), row, 1)
            keys.addWidget(kbd(fkey), row, 2)
            keys.addWidget(QLabel(what, objectName="muted"), row, 3)

        bar = QFrame(objectName="bar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(14, 12, 16, 12)
        bl.setSpacing(10)
        bl.addWidget(self.vanish_btn)
        bl.addWidget(self.timer_btn)
        bl.addWidget(self.back_btn)
        bl.addWidget(self.rec_btn)
        bl.addStretch()
        bl.addLayout(keys)

        status = QHBoxLayout()
        status.setSpacing(10)
        status.setContentsMargins(4, 0, 4, 0)
        self.level = QProgressBar()
        self.level.setRange(0, 100)
        self.level.setTextVisible(False)
        self.level.setFixedWidth(80)
        self.heard = QLabel("—", objectName="heard")
        self.heard.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.msg = QLabel("")
        self.msg.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.msg.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        status.addWidget(QLabel(tr("Microphone"), objectName="field"))
        status.addWidget(self.level)
        status.addWidget(self.heard, 2)
        status.addWidget(self.msg, 3)

        left = QVBoxLayout()
        left.setSpacing(12)
        # Update notice (hidden until a new release is found).
        self.update_bar = QFrame(objectName="updateBar")
        ub = QHBoxLayout(self.update_bar)
        ub.setContentsMargins(14, 8, 10, 8)
        ub.setSpacing(8)
        self.update_lbl = QLabel()
        self.update_prog = QProgressBar()
        self.update_prog.setRange(0, 100)
        self.update_prog.setTextVisible(False)
        self.update_prog.setFixedWidth(120)
        self.update_prog.hide()
        self.update_btn = QPushButton(objectName="chipBtn")
        self.update_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_btn.setStyleSheet(f"QPushButton {{ background: {GRAD}; color: white; border: none; }}")
        self.update_notes = QPushButton(tr("What's new"), objectName="ghost")
        self.update_skip = QPushButton(tr("Skip this version"), objectName="ghost")
        for b in (self.update_notes, self.update_skip):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        ub.addWidget(self.update_lbl, 1)
        ub.addWidget(self.update_prog)
        ub.addWidget(self.update_notes)
        ub.addWidget(self.update_skip)
        ub.addWidget(self.update_btn)
        self.update_bar.hide()
        self._release = None
        self.update_btn.clicked.connect(self._update_now)
        self.update_notes.clicked.connect(lambda: self._release and open_url(self._release.page_url))
        self.update_skip.clicked.connect(self._skip_update)
        self.bridge.update_found.connect(self._on_update_found)
        self.bridge.update_failed.connect(self._on_update_failed)
        self.bridge.update_progress.connect(
            lambda f: (self.update_prog.setValue(int(f * 100)),
                       self.update_lbl.setText(tr("Downloading update… {p}%").format(p=int(f * 100))))
        )
        self.bridge.update_ready.connect(self._on_update_ready)
        left.addWidget(self.update_bar)
        # "Clip saved" notice.
        self.clip_bar = QFrame(objectName="updateBar")
        cb = QHBoxLayout(self.clip_bar)
        cb.setContentsMargins(14, 8, 10, 8)
        cb.setSpacing(8)
        self.clip_lbl = QLabel()
        self.clip_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._clip_path = ""
        play = QPushButton(tr("Play"), objectName="chipBtn")
        play.clicked.connect(lambda: open_path(self._clip_path))
        folder = QPushButton(tr("Open folder"), objectName="chipBtn")
        folder.clicked.connect(lambda: open_path(str(Path(self._clip_path).parent)))
        hide = QPushButton("✕", objectName="ghost")
        hide.setToolTip(tr("Close"))
        hide.clicked.connect(self.clip_bar.hide)
        cb.addWidget(self.clip_lbl, 1)
        for b in (play, folder, hide):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            cb.addWidget(b)
        self.clip_bar.hide()
        left.addWidget(self.clip_bar)
        left.addWidget(self.preview, 1)
        left.addWidget(bar)
        left.addLayout(status)

        # ======================= right panel: tabs
        # --- Effect
        p_fx, l_fx = page()
        fx_items: list[tuple[str | None, str, str]] = []
        for cat, keys_ in effects.CATEGORIES:
            fx_items.append((None, tr(cat), ""))
            fx_items += [(k, tr(FX_SHORT.get(k, k)), "") for k in keys_ if k in effects.EFFECTS]
        fx_items.append((None, tr("Random"), ""))
        fx_items.append(("random", tr(FX_SHORT["random"]), "?"))
        self.fx_grid = TileGrid(fx_items)
        for k, (n, _c, _s) in effects.EFFECTS.items():
            self.fx_grid.tiles[k].setToolTip(tr(n))
        self.fx_grid.set_value(self.cfg.effect_key)
        self.fx_grid.tiles["lag"].set_image(lan_thumb())
        for k in ("loop", "awkward", "camoff"):
            self.fx_grid.tiles[k].set_image(prank_thumb(k))
        self.fx_desc = QLabel(objectName="desc")
        self.fx_desc.setWordWrap(True)
        self.dur = QSlider(Qt.Orientation.Horizontal)
        self.dur.setRange(10, 60)
        self.dur.setValue(int(self.cfg.effect_seconds * 10))
        self.dur_lbl = QLabel()
        self.vcam_chk = Toggle(tr("Send to the virtual camera"))
        self.vcam_chk.setChecked(self.cfg.virtual_cam)
        l_fx.addWidget(section(tr("Exit effect"), tr("How you disappear. Coming back plays the same effect in reverse.")))
        l_fx.addWidget(self.fx_desc)
        l_fx.addLayout(slider_row(tr("Duration"), self.dur, self.dur_lbl))
        self.snd_chk = Toggle(tr("Effect sounds"))
        self.snd_chk.setChecked(self.cfg.sounds)
        self.snd_vol = QSlider(Qt.Orientation.Horizontal)
        self.snd_vol.setRange(5, 100)
        self.snd_vol.setValue(self.cfg.sound_volume)
        self.snd_lbl = QLabel()
        listen = QPushButton(tr("Listen"), objectName="chipBtn")
        listen.setCursor(Qt.CursorShape.PointingHandCursor)
        listen.clicked.connect(self._listen)
        srow = QHBoxLayout()
        srow.addWidget(self.snd_chk, 1)
        srow.addWidget(listen)
        l_fx.addLayout(srow)
        l_fx.addLayout(slider_row(tr("Volume"), self.snd_vol, self.snd_lbl))
        l_fx.addWidget(self.fx_grid)
        l_fx.addSpacing(6)
        l_fx.addWidget(section(tr("Output to the call")))
        l_fx.addWidget(self.vcam_chk)
        meet = QLabel(tr("In Google Meet: <b>Settings → Video → {name}</b>").format(name=vcam.device_name()), objectName="muted")
        meet.setWordWrap(True)
        l_fx.addWidget(meet)
        self.cable_combo = QComboBox()
        self.cable_combo.addItem(tr("Only you hear them"), "")
        self.cables = sounds.find_cables()
        for _i, nm in self.cables:
            self.cable_combo.addItem(nm, nm)
        self.cable_combo.setCurrentIndex(max(0, self.cable_combo.findData(self.cfg.call_audio)))
        self.cable_hint = QLabel(objectName="muted")
        self.cable_hint.setWordWrap(True)
        l_fx.addSpacing(4)
        l_fx.addLayout(field(tr("Sounds in the call"), self.cable_combo))
        l_fx.addWidget(self.cable_hint)
        if not self.cables:
            self.cable_combo.setEnabled(False)
            get = QPushButton(tr("Get a virtual audio cable"), objectName="link")
            get.setCursor(Qt.CursorShape.PointingHandCursor)
            get.clicked.connect(lambda: open_url(sounds.CABLE_URL))
            l_fx.addWidget(get)
        self.snd_chk.toggled.connect(self._apply_sounds)
        self.snd_vol.valueChanged.connect(self._apply_sounds)
        self.cable_combo.currentIndexChanged.connect(self._apply_sounds)
        l_fx.addStretch()
        self.fx_grid.changed.connect(self._on_effect)
        self.dur.valueChanged.connect(self._apply_durations)
        self.vcam_chk.toggled.connect(self._restart_engine)

        # --- Background
        p_bg, l_bg = page()
        order = ["real", "blur", "image", "auto"] + [k for k, _ in bg_presets.MODES if k not in ("real", "blur", "image", "auto")]
        names = dict(bg_presets.MODES)
        glyphs = {"real": "◉", "blur": "◌", "image": "+", "auto": "✦"}
        self.bg_grid = TileGrid([(k, _short_bg(k, names[k]), glyphs.get(k, "")) for k in order])
        for k in order:
            self.bg_grid.tiles[k].setToolTip(tr(names[k]))
        self.bg_grid.set_value(self.cfg.bg_mode)
        self._bg_prev = self.bg_grid.value()
        self.bg_desc = QLabel(objectName="desc")
        self.bg_desc.setWordWrap(True)
        self.blur_sl = QSlider(Qt.Orientation.Horizontal)
        self.blur_sl.setRange(2, 14)
        self.blur_sl.setValue(int(self.cfg.blur_strength))
        self.blur_lbl = QLabel()
        self.blur_row = QWidget()
        self.blur_row.setLayout(slider_row(tr("Intensity"), self.blur_sl, self.blur_lbl))
        self.blur_row.layout().setContentsMargins(0, 0, 0, 0)
        self.pick_btn = QPushButton(tr("Change image…"))
        self.pick_btn.clicked.connect(self._pick_image)
        l_bg.addWidget(section(tr("Background"), tr("What others see behind you and when you vanish.")))
        l_bg.addWidget(self.bg_desc)
        l_bg.addWidget(self.blur_row)
        l_bg.addWidget(self.pick_btn)
        l_bg.addWidget(self.bg_grid)
        self.bg_grid.changed.connect(self._on_bg_mode)
        self.blur_sl.valueChanged.connect(self._apply_image)

        self.plate_box = QWidget()
        pb = QVBoxLayout(self.plate_box)
        pb.setContentsMargins(0, 8, 0, 0)
        pb.setSpacing(8)
        pb.addWidget(section(tr("Empty room"), tr("Needed to vanish with the real background.")))
        self.bg_thumb = QLabel(tr("Not captured"), objectName="bgThumb")
        self.bg_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.bg_thumb.setFixedHeight(170)
        self.bg_status = QLabel("", objectName="muted")
        self.bg_status.setWordWrap(True)
        cap_btn = QPushButton(tr("Capture background"))
        cap_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cap_btn.clicked.connect(lambda: self.engine and self.engine.capture_background())
        clr_btn = QPushButton(tr("Clear"), objectName="ghost")
        clr_btn.clicked.connect(lambda: self.engine and self.engine.clear_background())
        brow = QHBoxLayout()
        brow.addWidget(cap_btn, 1)
        brow.addWidget(clr_btn)
        pb.addWidget(self.bg_thumb)
        pb.addWidget(self.bg_status)
        pb.addLayout(brow)
        l_bg.insertWidget(4, self.plate_box)
        l_bg.addStretch()

        # --- Image
        p_img, l_img = page()
        self.frame_chk = Toggle(tr("Auto framing and tracking"))
        self.frame_chk.setChecked(self.cfg.auto_frame)
        self.zoom = QSlider(Qt.Orientation.Horizontal)
        self.zoom.setRange(10, 25)
        self.zoom.setValue(int(self.cfg.zoom_max * 10))
        self.zoom_lbl = QLabel()
        self.light_chk = Toggle(tr("Auto lighting"))
        self.light_chk.setChecked(self.cfg.auto_light)
        self.fill_chk = Toggle(tr("Fill light when backlit"))
        self.fill_chk.setChecked(self.cfg.fill_light)
        self.sharp_chk = Toggle(tr("Sharpness"))
        self.sharp_chk.setChecked(self.cfg.sharpen)
        l_img.addWidget(section(tr("Framing"), tr("The camera follows you and crops like a camera operator.")))
        l_img.addWidget(self.frame_chk)
        l_img.addLayout(slider_row(tr("Max zoom"), self.zoom, self.zoom_lbl))
        l_img.addSpacing(6)
        l_img.addWidget(section(tr("Light and quality"), tr("Fixes exposure and color by measuring your face.")))
        l_img.addWidget(self.light_chk)
        l_img.addWidget(self.fill_chk)
        l_img.addWidget(self.sharp_chk)
        l_img.addStretch()
        for wdg in (self.frame_chk, self.light_chk, self.fill_chk, self.sharp_chk):
            wdg.toggled.connect(self._apply_image)
        self.zoom.valueChanged.connect(self._apply_image)

        # --- Voice
        p_voice, l_voice = page()
        self.voice_chk = Toggle(tr("Listen for phrases (offline)"))
        self.voice_chk.setChecked(self.cfg.voice_enabled)
        self.vlang_combo = QComboBox()
        for code, label in i18n.SUPPORTED.items():
            if code in VOSK_MODELS:
                self.vlang_combo.addItem(label, code)
        self.vlang = self.cfg.voice_lang(i18n.language())
        self.vlang_combo.setCurrentIndex(max(0, self.vlang_combo.findData(self.vlang)))
        self.mic_combo = QComboBox()
        self.mic_combo.addItem(tr("System default"), -1)
        for i, nm in list_microphones():
            self.mic_combo.addItem(nm, i)
        self.mic_combo.setCurrentIndex(max(0, self.mic_combo.findData(self.cfg.mic_index)))
        self.exit_box = PhraseBox(self.cfg.phrases_for(self.vlang, "exit"), VIOLET, tr("Add a phrase to vanish…"))
        self.return_box = PhraseBox(self.cfg.phrases_for(self.vlang, "return"), CYAN, tr("Add a phrase to come back…"))
        l_voice.addWidget(section(tr("Voice activation"), tr("Say a phrase and you vanish. Everything runs on your computer.")))
        l_voice.addWidget(self.voice_chk)
        l_voice.addLayout(field(tr("Recognition language"), self.vlang_combo))
        l_voice.addLayout(field(tr("Microphone"), self.mic_combo))
        l_voice.addSpacing(4)
        l_voice.addWidget(section(tr("Phrases to vanish")))
        l_voice.addWidget(self.exit_box)
        l_voice.addSpacing(4)
        l_voice.addWidget(section(tr("Phrases to come back")))
        l_voice.addWidget(self.return_box)
        tip = QLabel(tr("Type a phrase and press Enter. Below the preview you'll see what the microphone hears."), objectName="muted")
        tip.setWordWrap(True)
        l_voice.addWidget(tip)
        self.words_lbl = QLabel()
        self.words_lbl.setStyleSheet(f"color: {LEVEL_COLOR['warn']}; font-size: 9pt;")
        self.words_lbl.setWordWrap(True)
        self.words_lbl.hide()
        l_voice.addWidget(self.words_lbl)

        # Favorites
        l_voice.addSpacing(8)
        l_voice.addWidget(section(tr("Favorites"), tr("A phrase or a shortcut that vanishes you with a specific effect.")))
        self.favs = FavoritesBox(self.cfg.favorites)
        l_voice.addWidget(self.favs)

        # Gestures
        l_voice.addSpacing(8)
        l_voice.addWidget(section(tr("Gestures"), tr("For when you can't talk. Hold the gesture for a second in front of the camera.")))
        self.gest_out, self.gest_in = QComboBox(), QComboBox()
        for combo, val in ((self.gest_out, self.cfg.gesture_exit), (self.gest_in, self.cfg.gesture_return)):
            for text, key in ((tr("Off"), ""), (tr("Raise your open palm"), "palm"), (tr("Cover your face with your hands"), "cover")):
                combo.addItem(text, key)
            combo.setCurrentIndex(max(0, combo.findData(val)))
        l_voice.addLayout(field(tr("To vanish"), self.gest_out))
        l_voice.addLayout(field(tr("To come back"), self.gest_in))

        # Automatic return
        l_voice.addSpacing(8)
        l_voice.addWidget(section(tr("Come back by itself"), tr("Time away before you reappear, if you don't do it yourself.")))
        self.auto_combo = QComboBox()
        self.auto_combo.addItem(tr("Never"), 0)
        for secs in (5, 10, 30, 60, 120, 300):
            self.auto_combo.addItem(
                tr("After {n} s").format(n=secs) if secs < 60 else tr("After {n} min").format(n=secs // 60), secs)
        self.auto_combo.setCurrentIndex(max(0, self.auto_combo.findData(self.cfg.auto_return)))
        l_voice.addWidget(self.auto_combo)
        l_voice.addStretch()
        self.favs.changed.connect(self._on_favorites)
        self.gest_out.currentIndexChanged.connect(self._apply_gestures)
        self.gest_in.currentIndexChanged.connect(self._apply_gestures)
        self.auto_combo.currentIndexChanged.connect(self._save)
        self.voice_chk.toggled.connect(self._restart_listener)
        self.mic_combo.currentIndexChanged.connect(self._restart_listener)
        self.mic_combo.currentIndexChanged.connect(self._apply_sounds)  # the call may be hearing that microphone
        self.vlang_combo.currentIndexChanged.connect(self._on_voice_language)
        self.exit_box.changed.connect(self._restart_listener)
        self.return_box.changed.connect(self._restart_listener)

        # --- Camera
        p_cam, l_cam = page()
        self.cam_combo = QComboBox()
        self.cameras = list_cameras()
        for c in self.cameras:
            self.cam_combo.addItem(c.name, c.index)
        idx = next((i for i, c in enumerate(self.cameras) if c.name == self.cfg.camera_name), None)
        if idx is None:
            idx = next((i for i, c in enumerate(self.cameras) if "c920" in c.name.lower() or "logi" in c.name.lower()), 0)
        self.cam_combo.setCurrentIndex(idx)
        self.res_combo = QComboBox()
        for wh in ("1920x1080", "1280x720"):
            self.res_combo.addItem(wh)
        self.res_combo.setCurrentText(f"{self.cfg.width}x{self.cfg.height}")
        self.res_combo.setToolTip(tr("The call output is 1280x720; capturing at 1080p gives auto framing room."))
        self.mirror_chk = Toggle(tr("Mirror"))
        self.mirror_chk.setChecked(self.cfg.mirror)
        self.mask_chk = Toggle(tr("Show detected silhouette"))
        l_cam.addWidget(section(tr("Camera"), tr("The webcam you use in the call.")))
        l_cam.addLayout(field(tr("Device"), self.cam_combo))
        l_cam.addLayout(field(tr("Capture resolution"), self.res_combo))
        l_cam.addWidget(self.mirror_chk)
        l_cam.addWidget(self.mask_chk)

        # Clips
        self.clip_fmt = QComboBox()
        self.clip_fmt.addItem(tr("MP4 video (up to {n} s)").format(n=int(clips.MAX_SECONDS["mp4"])), "mp4")
        self.clip_fmt.addItem(tr("Animated GIF (up to {n} s)").format(n=int(clips.MAX_SECONDS["gif"])), "gif")
        self.clip_fmt.setCurrentIndex(max(0, self.clip_fmt.findData(self.cfg.clip_format)))
        self.mark_chk = Toggle(tr("Add the «Made with Ghosted» mark"))
        self.mark_chk.setChecked(self.cfg.clip_watermark)
        self.clip_dir_lbl = QLabel(objectName="muted")
        self.clip_dir_lbl.setWordWrap(True)
        dir_btn = QPushButton(tr("Change folder…"))
        dir_btn.clicked.connect(self._pick_clip_dir)
        l_cam.addSpacing(6)
        l_cam.addWidget(section(tr("Clips"), tr("Record your vanish and share it. Only your video is saved, never the call or the sound.")))
        l_cam.addLayout(field(tr("Format"), self.clip_fmt))
        l_cam.addWidget(self.mark_chk)
        l_cam.addWidget(self.clip_dir_lbl)
        l_cam.addWidget(dir_btn)
        self._show_clip_dir()

        # In the background
        self.close_combo = QComboBox()
        for text, val in ((tr("Ask every time"), ""), (tr("Keep running in the background"), "tray"), (tr("Quit Ghosted"), "quit")):
            self.close_combo.addItem(text, val)
        self.close_combo.setCurrentIndex(max(0, self.close_combo.findData(self.cfg.close_action)))
        if QSystemTrayIcon.isSystemTrayAvailable():
            l_cam.addSpacing(6)
            l_cam.addWidget(section(tr("In the background"), tr("Control Ghosted from its icon next to the clock.")))
            l_cam.addLayout(field(tr("When closing the window"), self.close_combo))
            if system.autostart_supported():
                self.auto_chk = Toggle(tr("Start with the system"))
                self.auto_chk.setChecked(system.autostart_enabled())
                self.auto_chk.toggled.connect(self._set_autostart)
                l_cam.addWidget(self.auto_chk)
                hint = QLabel(
                    tr("It starts hidden, with the camera and the microphone off. The camera turns on by itself when a call opens "
                       "«Ghosted Camera», and off when the call ends.") if vcam.detects_calls() else
                    tr("It starts hidden, with the camera and the microphone off. Turn the camera on from the icon."),
                    objectName="muted",
                )
                hint.setWordWrap(True)
                l_cam.addWidget(hint)
        l_cam.addStretch()
        self.clip_fmt.currentIndexChanged.connect(self._save)
        self.mark_chk.toggled.connect(self._save)
        self.close_combo.currentIndexChanged.connect(self._save)
        self.cam_combo.currentIndexChanged.connect(self._restart_engine)
        self.res_combo.currentIndexChanged.connect(self._restart_engine)
        self.mirror_chk.toggled.connect(self._restart_engine)
        self.mask_chk.toggled.connect(lambda v: setattr(self.engine, "show_mask", v) if self.engine else None)

        # --- Segmented navigation
        self.stack = QStackedWidget()
        segbar = QFrame(objectName="segbar")
        sl = QHBoxLayout(segbar)
        sl.setContentsMargins(4, 4, 4, 4)
        sl.setSpacing(2)
        self.nav = QButtonGroup(self)
        for i, (title, pg) in enumerate(
            ((tr("Effect"), p_fx), (tr("Background"), p_bg), (tr("Image"), p_img), (tr("Control"), p_voice), (tr("Camera"), p_cam))
        ):
            self.stack.addWidget(pg)
            b = QPushButton(title, objectName="seg")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.nav.addButton(b, i)
            sl.addWidget(b)
            if i == 0:
                b.setChecked(True)
        self.nav.idClicked.connect(self.stack.setCurrentIndex)

        panel = QFrame(objectName="panel")
        panel.setFixedWidth(410)
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(12, 12, 4, 4)
        pv.setSpacing(0)
        seg_wrap = QHBoxLayout()
        seg_wrap.setContentsMargins(0, 0, 8, 0)
        seg_wrap.addWidget(segbar)
        pv.addLayout(seg_wrap)
        pv.addWidget(self.stack, 1)

        body = QHBoxLayout()
        body.setSpacing(16)
        body.addLayout(left, 1)
        body.addWidget(panel)

        root = QWidget(objectName="root")
        rl = QVBoxLayout(root)
        rl.setContentsMargins(20, 14, 20, 16)
        rl.setSpacing(14)
        rl.addLayout(header)
        rl.addLayout(body, 1)
        self.setCentralWidget(root)
        self.resize(1360, 840)

        # The mouse wheel never changes selectors or sliders.
        self._nowheel = NoWheel(self)
        for w in [x for t in (QComboBox, QSlider, QAbstractSpinBox) for x in self.findChildren(t)]:
            w.installEventFilter(self._nowheel)
            w.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        QShortcut(QKeySequence("F9"), self, activated=lambda: self._on_trigger("exit", "F9"))
        QShortcut(QKeySequence("F10"), self, activated=lambda: self._on_trigger("return", "F10"))
        self._register_hotkeys()
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = Tray(self, STYLE, {k: v[0] for k, v in STATE_UI.items()}, FX_SHORT)
            self.tray.show()
        self._call_timer = QTimer(self, interval=1500, timeout=self._watch_call)
        self._call_timer.start()
        self._tick_timer = QTimer(self, interval=200, timeout=self._tick_timers)
        self._tick_timer.start()
        self._update_timer_btn()
        self._update_rec_btn()
        self._generate_presets()
        self._refresh_image_tile()
        self._load_bg_image()
        self._apply_durations()
        self._restart_engine()
        self._restart_listener()
        if self.cfg.check_updates:
            QTimer.singleShot(4000, lambda: self._check_updates(manual=False))

    # ------------------------------------------------------------------ updates
    def _set_auto_updates(self, on: bool) -> None:
        self.cfg.check_updates = on
        self._save()

    def _check_updates(self, manual: bool) -> None:
        def run() -> None:
            try:
                self.bridge.update_found.emit(updater.check(), manual)
            except Exception as e:  # noqa: BLE001
                self.bridge.update_failed.emit(str(e), manual)

        threading.Thread(target=run, daemon=True).start()

    def _on_update_found(self, rel, manual: bool) -> None:
        if self._shut:
            return
        if rel is None:
            if manual:
                self._log(tr("You have the latest version ({v}).").format(v=brand.VERSION), "ok")
            return
        if rel.version == self.cfg.skip_version and not manual:
            return
        self._release = rel
        self.update_lbl.setText(tr("Ghosted {v} is available.").format(v=rel.version))
        self.update_btn.setText(tr("Update now") if rel.asset_url else tr("Download"))
        for w in (self.update_btn, self.update_notes, self.update_skip):
            w.setEnabled(True)
            w.show()
        self.update_prog.hide()
        self.update_bar.show()
        if self.tray is not None and not self.isVisible():
            self.tray.showMessage(brand.APP_NAME, tr("Ghosted {v} is available.").format(v=rel.version), brand.app_icon())

    def _on_update_failed(self, err: str, manual: bool) -> None:
        if self._release is not None and not self.update_btn.isEnabled():  # failed while downloading
            self.update_lbl.setText(tr("Update failed: {e}").format(e=err))
            self.update_prog.hide()
            for w in (self.update_btn, self.update_notes, self.update_skip):
                w.setEnabled(True)
                w.show()
        elif manual:
            self._log(tr("Could not check for updates: {e}").format(e=err), "warn")

    def _skip_update(self) -> None:
        if self._release:
            self.cfg.skip_version = self._release.version
            self._save()
        self.update_bar.hide()

    def _update_now(self) -> None:
        rel = self._release
        if rel is None:
            return
        if not rel.asset_url:
            open_url(rel.page_url)
            return
        self.update_btn.setEnabled(False)
        self.update_skip.hide()
        self.update_notes.hide()
        self.update_prog.setValue(0)
        self.update_prog.show()

        def run() -> None:
            try:
                path = updater.download(rel, lambda f: self.bridge.update_progress.emit(f))
                self.bridge.update_ready.emit(path)
            except Exception as e:  # noqa: BLE001
                self.bridge.update_failed.emit(str(e), True)

        threading.Thread(target=run, daemon=True).start()

    def _on_update_ready(self, path) -> None:
        self.update_lbl.setText(tr("Installing… Ghosted will reopen by itself."))
        self.update_prog.hide()
        try:
            self._shutdown()  # releases the camera before the installer replaces the files
            if self.instance is not None:
                self.instance.release()  # the new version may start before this one is gone
            updater.install(path)
        except Exception as e:  # noqa: BLE001
            self.update_lbl.setText(tr("Update failed: {e}").format(e=e))
            self._shut = False  # keep working with the current version
            if self.instance is not None:
                self.instance.acquire()
            if self.tray is not None:
                self.tray.show()
            self._call_timer.start()
            self._tick_timer.start()
            self._register_hotkeys()
            self._restart_engine()
            self._restart_listener()
            return
        QApplication.quit()

    # ------------------------------------------------------------------ language
    def _on_language(self) -> None:
        lang = str(self.lang_combo.currentData())
        if lang == self.cfg.language:
            return
        self.cfg.language = lang
        self._save()
        # Rebuild the window in the new language (the camera reopens).
        geo = self.geometry()
        self._shutdown()
        win = MainWindow(self.instance, camera_off=self._cam_off)
        win.setGeometry(geo)
        win.show()
        _WINDOWS.append(win)
        self.close()

    def _on_voice_language(self) -> None:
        # Save the previous language's phrases and load the new one's.
        self.cfg.set_phrases(self.vlang, "exit", self.exit_box.phrases())
        self.cfg.set_phrases(self.vlang, "return", self.return_box.phrases())
        self.vlang = str(self.vlang_combo.currentData())
        self.cfg.voice_language = self.vlang
        self.exit_box.set_phrases(self.cfg.phrases_for(self.vlang, "exit"))
        self.return_box.set_phrases(self.cfg.phrases_for(self.vlang, "return"))
        self._restart_listener()

    # ------------------------------------------------------------------ thumbnails
    def _generate_presets(self) -> None:
        """Generates the backgrounds in the background (used by the engine and the thumbnails)."""
        modes = [k for k, _ in bg_presets.MODES if k in bg_presets._GENERATORS]

        def run() -> None:
            for m in modes:
                img = bg_presets.preset(m, OUT_W, OUT_H)
                if self._shut:
                    return
                self.bridge.preset_ready.emit(m, img)

        threading.Thread(target=run, daemon=True).start()

    def _on_preset(self, mode: str, img: np.ndarray) -> None:
        if self._shut:
            return
        small = to_qimage(img).scaled(320, 180, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self._thumbs[mode] = small
        if mode in self.bg_grid.tiles:
            self.bg_grid.tiles[mode].set_image(small)
        for fx_key, theme in bg_presets.EFFECT_THEME.items():
            if theme == mode and fx_key in self.fx_grid.tiles:
                self.fx_grid.tiles[fx_key].set_image(small)
        mix = ["nebula", "golden", "synthwave", "scifi", "matrix"]
        if all(m in self._thumbs for m in mix) and self.bg_grid.tiles["auto"].img is None:
            mos = mosaic([self._thumbs[m] for m in mix])
            self.bg_grid.tiles["auto"].set_image(mos)
            self.fx_grid.tiles["random"].set_image(mos)
        if mode == str(self.bg_grid.value()):
            self._load_bg_image()
            self._apply_image()

    def _refresh_image_tile(self) -> None:
        img = bg_presets.load_image(self.cfg.bg_image_path, 320, 180) if self.cfg.bg_image_path else None
        self.bg_grid.tiles["image"].set_image(to_qimage(img) if img is not None else None)

    def _refresh_plate_tiles(self) -> None:
        img = self._plate_img
        self.bg_grid.tiles["real"].set_image(img)
        if img is None:
            self.bg_grid.tiles["blur"].set_image(None)
            return
        tiny = img.scaled(24, 14, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.bg_grid.tiles["blur"].set_image(
            tiny.scaled(320, 180, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        )

    # ------------------------------------------------------------------ helpers
    def _log(self, text: str, level: str = "info") -> None:
        self.msg.setStyleSheet(f"color: {LEVEL_COLOR.get(level, MUTED)};")
        self.msg.setText(text)
        self.msg.setToolTip(text)

    def _update_chips(self) -> None:
        for chip, on, label in (
            (self.chip_vcam, self.vcam_chk.isChecked(), tr("Virtual camera")),
            (self.chip_voice, self.voice_chk.isChecked(), tr("Voice")),
        ):
            dot = "#34d399" if on else "#565b6d"
            chip.setText(f"<span style='color:{dot}'>●</span>&nbsp; {label} {tr('on') if on else tr('off')}")
            chip.setProperty("on", "true" if on else "false")
            chip.style().unpolish(chip)
            chip.style().polish(chip)

    def _save(self) -> None:
        c = self.cfg
        c.camera_name = self.cam_combo.currentText()
        w, h = self.res_combo.currentText().split("x")
        c.width, c.height = int(w), int(h)
        c.mic_index = int(self.mic_combo.currentData())
        c.mirror = self.mirror_chk.isChecked()
        c.virtual_cam = self.vcam_chk.isChecked()
        c.voice_enabled = self.voice_chk.isChecked()
        c.set_phrases(self.vlang, "exit", self.exit_box.phrases())
        c.set_phrases(self.vlang, "return", self.return_box.phrases())
        c.effect_seconds = self.dur.value() / 10
        c.effect_key = self.fx_grid.value()
        c.auto_frame = self.frame_chk.isChecked()
        c.zoom_max = self.zoom.value() / 10
        c.auto_light = self.light_chk.isChecked()
        c.fill_light = self.fill_chk.isChecked()
        c.sharpen = self.sharp_chk.isChecked()
        c.bg_mode = self.bg_grid.value()
        c.blur_strength = float(self.blur_sl.value())
        c.favorites = self.favs.items()
        c.gesture_exit = str(self.gest_out.currentData())
        c.gesture_return = str(self.gest_in.currentData())
        c.auto_return = int(self.auto_combo.currentData())
        c.sounds = self.snd_chk.isChecked()
        c.sound_volume = self.snd_vol.value()
        if self.cables:  # keep the choice if the cable is not there right now
            c.call_audio = str(self.cable_combo.currentData())
        c.clip_format = str(self.clip_fmt.currentData())
        c.clip_watermark = self.mark_chk.isChecked()
        c.close_action = str(self.close_combo.currentData())
        c.save()
        self._update_chips()

    def _on_bg_mode(self, mode: str) -> None:
        if mode == "image" and not self.cfg.bg_image_path:
            if not self._pick_image():
                self.bg_grid.set_value(self._bg_prev)
                return
        self._bg_prev = mode
        self._load_bg_image()
        self._apply_image()

    def _pick_image(self) -> bool:
        path, _ = QFileDialog.getOpenFileName(
            self, tr("Choose background"), self.cfg.bg_image_path or "", tr("Images (*.jpg *.jpeg *.png *.webp *.bmp)")
        )
        if not path:
            return False
        if bg_presets.load_image(path, 64, 36) is None:
            self._log(tr("Could not open that image."), "error")
            return False
        self.cfg.bg_image_path = path
        self._refresh_image_tile()
        self.bg_grid.set_value("image")
        self._bg_prev = "image"
        self._load_bg_image()
        self._apply_image()
        return True

    def _load_bg_image(self) -> None:
        mode = self.bg_grid.value()
        if mode in bg_presets._GENERATORS and mode not in self._thumbs:
            img = None  # still being generated: applied when done
        else:
            img = bg_presets.make(mode, OUT_W, OUT_H, self.cfg.bg_image_path)
        self._bg_img = img
        if self.engine:
            self.engine.bg_image = img

    def _apply_image(self) -> None:
        self.zoom_lbl.setText(f"{self.zoom.value() / 10:.1f}×")
        self.blur_lbl.setText(f"{self.blur_sl.value()}")
        self.zoom.setEnabled(self.frame_chk.isChecked())
        self.fill_chk.setEnabled(self.light_chk.isChecked())
        mode = self.bg_grid.value()
        self.blur_row.setVisible(mode == "blur")
        self.pick_btn.setVisible(mode == "image")
        # The empty room is needed when the real room is visible.
        fx = self.fx_grid.value()
        real_auto = mode == "auto" and bg_presets.theme_for(fx) is None
        self.plate_box.setVisible(mode in ("real", "blur") or real_auto)
        if mode == "auto":
            if fx == "random":
                self.bg_desc.setText(tr("The scenery changes with every random effect."))
            elif real_auto:
                self.bg_desc.setText(tr("Now: <b>your real room</b>, so «{fx}» looks real.").format(fx=tr(FX_SHORT.get(fx, fx))))
            else:
                theme = dict(bg_presets.MODES).get(bg_presets.theme_for(fx), "")
                self.bg_desc.setText(
                    tr("Now: <b>{theme}</b>, matching «{fx}».").format(theme=tr(theme).split(" · ")[0], fx=tr(FX_SHORT.get(fx, fx)))
                )
            self.bg_desc.show()
        elif mode == "real":
            self.bg_desc.setText(tr("Your room as it is. When you vanish, the empty room shows."))
            self.bg_desc.show()
        else:
            self.bg_desc.hide()
        if self.engine:
            e = self.engine
            e.auto_frame = self.frame_chk.isChecked()
            e.zoom_max = self.zoom.value() / 10
            e.bg_mode = mode
            e.bg_image = getattr(self, "_bg_img", None)
            e.blur_strength = float(self.blur_sl.value())
            e.enhancer.auto_light = self.light_chk.isChecked()
            e.enhancer.fill_light = self.fill_chk.isChecked()
            e.enhancer.sharpen = self.sharp_chk.isChecked()
        self._save()

    def _apply_durations(self) -> None:
        secs = self.dur.value() / 10
        self.dur_lbl.setText(f"{secs:.1f} s")
        key = self.fx_grid.value()
        self.fx_desc.setText(tr(FX_DESC.get(key, "")))
        if self.engine:
            self.engine.effect_seconds = secs
            self.engine.return_seconds = max(1.0, secs * 0.8)
            self.engine.effect_key = key
        self._save()

    def _on_effect(self, key: str) -> None:
        if key != "random":
            self.dur.setValue(int(effects.recommended_seconds(key) * 10))  # duration designed for each effect
        self._apply_durations()
        self._apply_image()

    def _register_hotkeys(self) -> None:
        for s in getattr(self, "_local_keys", ()):
            s.deleteLater()
        self._local_keys: list[QShortcut] = []
        wanted = [(self.cfg.hotkey_exit, "exit"), (self.cfg.hotkey_return, "return")]
        wanted += [(f["hotkey"], "fav:" + f["effect"]) for f in self.favs.items() if f["hotkey"]]
        try:
            import keyboard

            for remove in getattr(self, "_global_keys", ()):
                remove()
            self._global_keys: list = []
            for combo, kind in wanted:
                try:
                    self._global_keys.append(
                        keyboard.add_hotkey(key_name(combo), lambda k=kind: self.bridge.trigger.emit(k, tr("shortcut"))))
                except ValueError:
                    self._log(tr("That shortcut can't be used: {k}").format(k=combo), "warn")
        except Exception as e:  # noqa: BLE001
            self._log(tr("Global shortcuts not available: {e}").format(e=e), "warn")
            for combo, kind in wanted:  # at least inside the window
                self._local_keys.append(
                    QShortcut(QKeySequence(combo), self, activated=lambda k=kind: self._on_trigger(k, tr("shortcut"))))

    # ------------------------------------------------------------------ video engine
    def _restart_engine(self) -> None:
        if not self.cameras:
            self.preview.placeholder = tr("No cameras found.")
            self.preview.update()
            return
        self._save()
        if self.engine:
            self.engine.stop()
            self.engine.wait(3000)
            self.engine = None
        self.preview.count = -1.0
        self._update_cam_btn()
        self.rec_btn.setEnabled(not self._cam_off)
        if self._cam_off:
            self._state = "off"
            self._cancel_timers()
            self._apply_gestures()
            self._apply_sounds()
            self.timer_btn.setEnabled(False)
            self.preview.placeholder = tr("Camera and microphone off")
            self.preview.img = None
            self.preview.update()
            self.vanish_btn.setEnabled(False)
            self.back_btn.setEnabled(False)
            if self.tray is not None:
                self.tray.set_state("off")
            return
        self.preview.placeholder = tr("Starting camera…")
        self.preview.img = None
        self.preview.update()
        self.engine = VideoEngine(
            int(self.cam_combo.currentData()),
            self.cam_combo.currentText(),
            self.cfg.width,
            self.cfg.height,
            self.cfg.fps,
            self.cfg.mirror,
            self.cfg.virtual_cam,
        )
        self.engine.show_mask = self.mask_chk.isChecked()
        self.engine.preview_on = self.isVisible()
        self.engine.recorder = self._recorder
        self.engine.frame_ready.connect(self._on_frame)
        self.engine.status.connect(self._on_status)
        self.engine.countdown.connect(self._on_countdown)
        self.engine.background_changed.connect(self._on_background)
        self.engine.message.connect(self._log)
        self.engine.effect_started.connect(self._on_effect_started)
        self.engine.want_history = any(effects.needs_history(f["effect"]) for f in self.favs.items())
        self._apply_gestures()
        self._apply_sounds()
        self._apply_durations()
        self._apply_image()
        self.engine.start()

    def _on_frame(self, img: QImage) -> None:
        if self.sender() is self.engine:
            self.preview.set_frame(img)

    def _on_status(self, state: str, fps: float, zoom: float) -> None:
        if self.sender() is not self.engine:  # late signal from an engine that was stopped
            return
        if self.tray is not None:
            self.tray.set_state(state)
        if state != self._state:
            self._state = state
            self._return_at = 0.0
            if state == "gone" and self.cfg.auto_return:
                self._return_at = time.monotonic() + self.cfg.auto_return
            elif state in ("vanishing", "gone"):
                self._vanish_at = 0.0
                self._update_timer_btn()
        self.timer_btn.setEnabled(state in ("live", "returning") or bool(self._vanish_at))
        if self._recorder is not None:
            self._update_rec_btn()
            if self._recorder.full:
                self._stop_clip()
        self.preview.state = state
        self.preview.fps = fps
        self.preview.zoom = zoom
        self.vanish_btn.setEnabled(state in ("live", "returning"))
        self.back_btn.setEnabled(state in ("gone", "vanishing"))

    def _on_countdown(self, secs: float) -> None:
        self.preview.count = secs

    def _on_background(self, img: QImage | None) -> None:
        self._plate_img = img
        self._refresh_plate_tiles()
        if img is None:
            self.bg_thumb.setPixmap(QPixmap())
            self.bg_thumb.setText(tr("Not captured"))
            self.bg_status.setText(
                tr("Press «Capture background» and step out of the shot: you'll have 5 seconds. "
                   "Without it the app improvises and leftovers show.")
            )
            return
        pix = QPixmap.fromImage(img).scaled(
            self.bg_thumb.width() - 4, 166, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        self.bg_thumb.setPixmap(pix)
        self.bg_status.setText(tr("Background ready. If you move the camera or the light changes a lot, capture it again."))

    # ------------------------------------------------------------------ voice
    def _restart_listener(self) -> None:
        self._save()
        if self.listener:
            self.listener.stop()
            self.listener = None
        if self._cam_off:  # nothing to trigger: the microphone is released too
            self.heard.setText(tr("(voice off)"))
            return
        self.mic_combo.setEnabled(self.cfg.voice_enabled)
        self.vlang_combo.setEnabled(self.cfg.voice_enabled)
        if not self.cfg.voice_enabled:
            self.heard.setText(tr("(voice off)"))
            return
        self.heard.setText(tr("Listening…"))
        self.listener = PhraseListener(
            self.cfg.mic_index,
            self.exit_box.phrases(),
            self.return_box.phrases(),
            on_trigger=lambda k, p: self.bridge.trigger.emit(k, p),
            on_text=lambda t: self.bridge.heard.emit(t),
            on_error=lambda e: self.bridge.error.emit(e),
            on_level=lambda v: self.bridge.level.emit(v),
            language=self.vlang,
            favorites=[("fav:" + f["effect"], f["phrase"]) for f in self.favs.items() if f["phrase"]],
            on_unknown=lambda w: self.bridge.unknown_words.emit(w),
        )
        self.listener.start()

    def _on_trigger(self, kind: str, phrase: str) -> None:
        if not self.engine:
            return
        if kind.startswith("fav:"):
            if self._state in ("live", "returning"):
                self._log(tr("You vanish ({how})").format(how=phrase), "ok")
                self.engine.vanish(kind[4:])
        elif kind == "exit":
            self._log(tr("You vanish ({how})").format(how=phrase), "ok")
            self.engine.vanish()
        else:
            self._log(tr("Back ({how})").format(how=phrase), "ok")
            self.engine.come_back()

    # ------------------------------------------------------------------ timers
    def _on_timer_btn(self) -> None:
        if self._vanish_at:
            self._cancel_timers()
            self._log(tr("Timer canceled."))
        else:
            self.timer_menu.popup(self.timer_btn.mapToGlobal(QPoint(0, -self.timer_menu.sizeHint().height() - 4)))

    def vanish_in(self, seconds: int) -> None:
        if self._state in ("live", "returning"):
            self._vanish_at = time.monotonic() + seconds
            self._tick_timers()

    def _cancel_timers(self) -> None:
        self._vanish_at = self._return_at = 0.0
        self._update_timer_btn()

    def _update_timer_btn(self) -> None:
        on = bool(self._vanish_at)
        self.timer_btn.setText(f"{self._left(self._vanish_at)}  ✕" if on else "")
        self.timer_btn.setToolTip(tr("Cancel the timer") if on else tr("Vanish in… (timer)"))
        if self.timer_btn.property("on") != ("true" if on else "false"):
            self.timer_btn.setProperty("on", "true" if on else "false")
            self.timer_btn.style().unpolish(self.timer_btn)
            self.timer_btn.style().polish(self.timer_btn)

    @staticmethod
    def _left(at: float) -> int:
        return max(1, int(at - time.monotonic() + 0.999))

    def _tick_timers(self) -> None:
        now = time.monotonic()
        if self._vanish_at:
            if now >= self._vanish_at:
                self._vanish_at = 0.0
                self._on_trigger("exit", tr("timer"))
            else:
                self._log(tr("You vanish in {n} s…").format(n=self._left(self._vanish_at)))
            self._update_timer_btn()
        elif self._return_at:
            if now >= self._return_at:
                self._return_at = 0.0
                self._on_trigger("return", tr("timer"))
            else:
                self._log(tr("You come back in {n} s…").format(n=self._left(self._return_at)))

    # ------------------------------------------------------------------ favorites and gestures
    def _on_favorites(self) -> None:
        if self.engine:
            self.engine.want_history = any(effects.needs_history(f["effect"]) for f in self.favs.items())
        self._register_hotkeys()
        self._restart_listener()

    def _on_unknown_words(self, words: list[str]) -> None:
        self.words_lbl.setVisible(bool(words))
        if words:
            text = tr("The recognizer doesn't know: {words}. Phrases with those words won't work; try other words.")
            self.words_lbl.setText(text.format(words=", ".join(f"«{w}»" for w in words)))

    def _apply_gestures(self) -> None:
        self._save()
        want = self.engine is not None and not self._cam_off and bool(self.cfg.gesture_exit or self.cfg.gesture_return)
        if want and (self._watcher is None or not self._watcher.is_alive()):
            self._watcher = GestureWatcher(self.bridge.gesture.emit, self.bridge.error.emit)
            self._watcher.start()
        elif not want and self._watcher is not None:
            self._watcher.stop()
            self._watcher = None
        if self.engine:
            self.engine.gestures = self._watcher

    def _on_gesture(self, name: str) -> None:
        if name == self.cfg.gesture_exit and self._state in ("live", "returning"):
            self._on_trigger("exit", tr("gesture"))
        elif name == self.cfg.gesture_return and self._state == "gone":
            self._on_trigger("return", tr("gesture"))

    # ------------------------------------------------------------------ sounds
    def _apply_sounds(self) -> None:
        self._save()
        self.snd_lbl.setText(f"{self.snd_vol.value()}%")
        cable = next((i for i, nm in self.cables if nm == self.cable_combo.currentData()), None)
        if not self.cables:
            hint = tr("For the call to hear them you need a virtual audio cable, like VB-CABLE (free). Install it and restart Ghosted.")
        elif cable is None:
            hint = tr("To make the call hear them, choose your virtual audio cable.")
        else:
            hint = tr("The call hears them too: in your call, choose the cable's output (for example «CABLE Output») as the microphone. "
                      "Your voice goes through Ghosted: keep it open and the camera on.")
        self.cable_hint.setText(hint)
        # The cable carries your voice, so it stays open even with the effect sounds turned off.
        want = (self.cfg.mic_index, cable) if cable is not None and not self._cam_off and not self._shut else None
        have = (self._call_bridge.mic_index, self._call_bridge.out_index) if self._call_bridge is not None else None
        if want != have:
            if self._call_bridge is not None:
                self._call_bridge.stop()
                self._call_bridge = None
            if want is not None:
                bridge = sounds.CallBridge(*want)
                try:
                    bridge.start()
                    self._call_bridge = bridge
                except Exception as e:  # noqa: BLE001
                    self._log(tr("Could not send the sound to the call: {e}").format(e=e), "error")

    def _play(self, key: str, mode: str, seconds: float, to_call: bool) -> None:
        samples = sounds.synth(key, mode, seconds)
        if samples is None:
            return
        samples = samples * (self.snd_vol.value() / 100) ** 2
        if to_call and self._call_bridge is not None:
            self._call_bridge.mixer.add(samples)
        try:
            self._player.play(samples)
        except Exception as e:  # noqa: BLE001
            self._log(tr("Could not play the sound: {e}").format(e=e), "warn")

    def _on_effect_started(self, key: str, mode: str, seconds: float) -> None:
        if self.cfg.sounds and self.sender() is self.engine:
            self._play(key, mode, seconds, to_call=True)

    def _listen(self) -> None:
        key = self.fx_grid.value()
        if key == "random":
            key = "portal"
        if key in sounds.SILENT:
            self._log(tr("This prank is silent, so it looks real."))
            return
        self._play(key, "out", self.dur.value() / 10, to_call=False)

    # ------------------------------------------------------------------ clips
    @property
    def recording(self) -> bool:
        return self._recorder is not None

    def _clip_folder(self) -> Path:
        return Path(self.cfg.clip_dir) if self.cfg.clip_dir else clips.default_dir()

    def _show_clip_dir(self) -> None:
        self.clip_dir_lbl.setText(str(self._clip_folder()))

    def _pick_clip_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, tr("Choose where to save the clips"), str(self._clip_folder()))
        if path:
            self.cfg.clip_dir = path
            self._show_clip_dir()
            self._save()

    def _update_rec_btn(self) -> None:
        r = self._recorder
        self.rec_btn.setText("●  " + tr("Record clip") if r is None else f"■  {int(r.seconds) // 60}:{int(r.seconds) % 60:02d}")
        on = "false" if r is None else "true"
        if self.rec_btn.property("on") != on:
            self.rec_btn.setProperty("on", on)
            self.rec_btn.style().unpolish(self.rec_btn)
            self.rec_btn.style().polish(self.rec_btn)

    def _toggle_clip(self) -> None:
        if self._recorder is not None:
            self._stop_clip()
            return
        if self.engine is None:
            return
        fmt = self.cfg.clip_format if self.cfg.clip_format in clips.FORMATS else "mp4"
        try:
            path = clips.new_path(self._clip_folder(), fmt)
        except OSError as e:
            self._log(tr("Could not save the clip: {e}").format(e=e), "error")
            return
        mark = clips.watermark(tr("Made with Ghosted")) if self.cfg.clip_watermark else None
        self._recorder = clips.ClipRecorder(path, fmt, self.bridge.clip_done.emit, mark)
        self._recorder.start()
        self.engine.recorder = self._recorder
        self.clip_bar.hide()
        self._log(tr("Recording…"))
        self._update_rec_btn()

    def _stop_clip(self) -> clips.ClipRecorder | None:
        """Stops recording. The writer thread finishes the file and then _on_clip_done() is called."""
        rec, self._recorder = self._recorder, None
        if rec is None:
            return None
        if self.engine:
            self.engine.recorder = None
        rec.stop()
        self._log(tr("Saving clip…"))
        self._update_rec_btn()
        return rec

    def _on_clip_done(self, path: str, seconds: float, error: str) -> None:
        if self._shut:
            return
        if self._recorder is not None and str(self._recorder.path) == path:  # it failed while recording
            self._stop_clip()
        if error:
            text = tr("Could not save the clip: {e}").format(e=error)
            self._log(text, "error")
        else:
            text = tr("Clip saved ({s:.0f} s): {name}").format(s=seconds, name=Path(path).name)
            self._clip_path = path
            self.clip_lbl.setText(text)
            self.clip_lbl.setToolTip(path)
            self.clip_bar.show()
            self._log("")
        if self.tray is not None and not self.isVisible():
            self.tray.showMessage(brand.APP_NAME, text, brand.app_icon())

    # ------------------------------------------------------------------ camera on/off
    def _update_cam_btn(self) -> None:
        self.cam_btn.setText(tr("Turn camera on") if self._cam_off else tr("Turn camera off"))

    def toggle_camera(self) -> None:
        self.set_camera(self._cam_off)

    def set_camera(self, on: bool, by_call: bool = False) -> None:
        """Off releases the webcam and the microphone (the light goes out and other apps can use them)."""
        if on != self._cam_off:
            return
        if not on:
            self._stop_clip()
        self._cam_off = not on
        self._auto_on = on and by_call
        self._call_seen = time.monotonic()
        self._call_gone = by_call  # turned off by hand during a call: that same call won't turn it on again
        self._restart_engine()
        self._restart_listener()

    def _watch_call(self) -> None:
        """Camera off: a call that opens Ghosted Camera turns it on. If the window stays hidden, it goes off after the call."""
        if self._shut:
            return
        now = time.monotonic()
        if self._cam_off:
            if not self.cfg.virtual_cam or not self.cameras:
                return
            if not vcam.call_waiting():
                self._call_gone = True
            elif self._call_gone:
                self.set_camera(True, by_call=True)
                if self.tray is not None and not self.isVisible():
                    self.tray.showMessage(tr("Camera on"), tr("A call opened «Ghosted Camera»."), brand.app_icon())
        elif self._auto_on:
            if self.engine is None or self.engine.call_active is not False or self.isVisible():
                self._call_seen = now
            elif now - self._call_seen > 15:
                self.set_camera(False, by_call=True)

    # ------------------------------------------------------------------ window, tray and guide
    def choose_effect(self, key: str) -> None:
        self.fx_grid.set_value(key)
        self._on_effect(key)

    def show_window(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()
        self.first_run()

    def first_run(self) -> None:
        if not self.cfg.onboarded and self.cameras:
            self.cfg.onboarded = True
            self._save()
            QTimer.singleShot(300, self.open_guide)

    def open_guide(self) -> None:
        if self._shut:
            return
        from .guide import SetupGuide

        self.set_camera(True)
        SetupGuide(self).exec()

    def _set_autostart(self, on: bool) -> None:
        try:
            system.set_autostart(on)
        except OSError as e:
            self._log(tr("Could not change the startup setting: {e}").format(e=e), "error")
            self.auto_chk.blockSignals(True)
            self.auto_chk.setChecked(not on)
            self.auto_chk.blockSignals(False)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self.engine:
            self.engine.preview_on = True

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        if self.engine and not self.isVisible():
            self.engine.preview_on = False

    # ------------------------------------------------------------------ shutdown
    def _ask_close(self) -> str:
        """What to do when closing the window: "tray", "quit" or "" (cancel)."""
        box = QMessageBox(self)
        box.setWindowTitle(brand.APP_NAME)
        box.setText(f"<b>{tr('Close Ghosted?')}</b>")
        box.setInformativeText(
            tr("Ghosted can keep running next to the clock, so your phrases and shortcuts still work. "
               "If you quit, the call stops receiving your video.")
        )
        remember = QCheckBox(tr("Remember my choice"))
        box.setCheckBox(remember)
        keep = box.addButton(tr("Keep running in the background"), QMessageBox.ButtonRole.AcceptRole)
        leave = box.addButton(tr("Quit Ghosted"), QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton(tr("Cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setEscapeButton(cancel)
        box.setDefaultButton(keep)
        box.exec()
        clicked = box.clickedButton()
        action = "tray" if clicked is keep else "quit" if clicked is leave else ""
        if action and remember.isChecked():
            self.close_combo.setCurrentIndex(self.close_combo.findData(action))  # this saves it
        return action

    def end_session(self) -> None:
        self._ending = True

    def quit_app(self) -> None:
        self._shutdown()
        QApplication.quit()

    def _shutdown(self) -> None:
        if self._shut:
            return
        rec = self._stop_clip()
        self._shut = True
        self._save()
        self._call_timer.stop()
        self._tick_timer.stop()
        if self._watcher is not None:
            self._watcher.stop()
            self._watcher.join(3)  # it may be loading the models or inside MediaPipe
            self._watcher = None
        if self._call_bridge is not None:
            self._call_bridge.stop()
            self._call_bridge = None
        self._player.close()
        if self.tray is not None:
            self.tray.hide()
        if self.listener:
            self.listener.stop()
            self.listener = None
        if self.engine:
            self.engine.stop()
            self.engine.wait(3000)
            self.engine = None
        if rec is not None:
            rec.join(20)  # let the file be finished
        try:
            import keyboard

            keyboard.unhook_all_hotkeys()
            self._global_keys = []
        except Exception:  # noqa: BLE001
            pass

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._shut:
            super().closeEvent(event)
            return
        if self.tray is None or self._ending:
            action = "quit"
        else:
            action = self.cfg.close_action or self._ask_close()
        if action == "quit":
            super().closeEvent(event)
            self.quit_app()
            return
        event.ignore()
        if action == "tray":
            self.hide()
            if not self._told:
                self._told = True
                self.tray.showMessage(
                    tr("Ghosted is still running"),
                    tr("Your camera is off. Right-click this icon to turn it on or quit.") if self._cam_off else
                    tr("Your camera is on. Right-click this icon to vanish, turn the camera off or quit."),
                    brand.app_icon(),
                )
