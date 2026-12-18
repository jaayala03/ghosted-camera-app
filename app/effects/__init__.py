"""Catalog of exit/return effects."""
from __future__ import annotations

import random

from ..i18n import register
from .arcade import BlocksEffect, GameOverEffect
from .beam import BeamEffect
from .dust import DustEffect
from .glitch import GlitchEffect
from .matrix import MatrixEffect
from .movie import BurnEffect, CartoonEffect, CloakEffect, FlashEffect, TimeTrailEffect, UfoEffect
from .pop import BagEffect, MilkEffect
from .portal import PortalEffect
from .prank import LagEffect, VhsEffect
from .prank2 import AwkwardEffect, CameraOffEffect, ClonesEffect, LoopEffect, TinyEffect
from .shatter import BlockBreakEffect, EliminatedEffect, FreezeEffect
from .smoke import SmokeEffect

# key → (visible name in English, class, recommended seconds). Names are translated with i18n.
EFFECTS = {
    "matrix": ("Matrix: code rain", MatrixEffect, 3.0),
    "portal": ("Portal", PortalEffect, 2.6),
    "dust": ("Golden dust", DustEffect, 3.0),
    "beam": ("Teleport", BeamEffect, 2.4),
    "smoke": ("Ninja smoke", SmokeEffect, 2.4),
    "glitch": ("Glitch", GlitchEffect, 1.4),
    "milk": ("Milk carton «MISSING»", MilkEffect, 1.6),
    "bag": ("Paper bag", BagEffect, 2.4),
    # Video games
    "gameover": ("Game Over 8-bit", GameOverEffect, 2.6),
    "blocks": ("Falling blocks", BlocksEffect, 3.2),
    "eliminated": ("Eliminated", EliminatedEffect, 2.4),
    "blockbreak": ("Block break", BlockBreakEffect, 2.2),
    # Movies
    "ufo": ("UFO abduction", UfoEffect, 3.4),
    "flash": ("Memory-wipe flash", FlashEffect, 1.4),
    "cloak": ("Invisible camouflage", CloakEffect, 2.8),
    "timetrail": ("Fire trail", TimeTrailEffect, 2.2),
    "burn": ("Burning photo", BurnEffect, 3.0),
    "freeze": ("Frozen", FreezeEffect, 3.0),
    "cartoon": ("Cartoon escape", CartoonEffect, 1.8),
    # Pranks
    "lag": ("My internet dropped", LagEffect, 4.0),
    "vhs": ("VHS rewind", VhsEffect, 2.6),
    "loop": ("Security loop", LoopEffect, 1.0),
    "awkward": ("Frozen on your worst face", AwkwardEffect, 4.0),
    "camoff": ("Fake camera off", CameraOffEffect, 3.0),
    "clones": ("Clones", ClonesEffect, 3.0),
    "tiny": ("Tiny as an ant", TinyEffect, 4.5),
}

register({
    "Matrix: code rain": "Matrix: lluvia de código",
    "Portal": "Portal",
    "Golden dust": "Polvo dorado",
    "Teleport": "Teletransporte",
    "Ninja smoke": "Humo ninja",
    "Glitch": "Glitch",
    "Milk carton «MISSING»": "Cartón de leche «SE BUSCA»",
    "Paper bag": "Bolsa de papel",
    "Game Over 8-bit": "Game Over 8-bit",
    "Falling blocks": "Bloques que caen",
    "Eliminated": "Eliminado",
    "Block break": "Bloque roto",
    "UFO abduction": "Abducción OVNI",
    "Memory-wipe flash": "Destello que borra la memoria",
    "Invisible camouflage": "Camuflaje invisible",
    "Fire trail": "Estela de fuego",
    "Burning photo": "Foto que se quema",
    "Frozen": "Congelado",
    "Cartoon escape": "Huida de dibujos animados",
    "My internet dropped": "Se me cayó el internet",
    "VHS rewind": "Rebobinado VHS",
    "Security loop": "Bucle de vigilancia",
    "Frozen on your worst face": "Congelado en tu peor cara",
    "Fake camera off": "Cámara apagada falsa",
    "Clones": "Clones",
    "Tiny as an ant": "Diminuto como una hormiga",
    "Classics": "Clásicos",
    "Video games": "Videojuegos",
    "Movies": "Películas",
    "Pranks": "Bromas",
})

# Groups for the UI (in order).
CATEGORIES = [
    ("Classics", ["matrix", "portal", "dust", "beam", "smoke", "glitch", "milk", "bag"]),
    ("Video games", ["gameover", "blocks", "eliminated", "blockbreak"]),
    ("Movies", ["ufo", "flash", "cloak", "timetrail", "burn", "freeze", "cartoon"]),
    ("Pranks", ["lag", "awkward", "loop", "camoff", "vhs", "clones", "tiny"]),
]


def create(key: str):
    if key == "random":
        key = random.choice(list(EFFECTS))
    _, cls, _ = EFFECTS.get(key, EFFECTS["matrix"])
    fx = cls()
    fx.key = key
    return fx


def needs_history(key: str) -> bool:
    """Whether the effect replays the last seconds of video (the engine then records them)."""
    entry = EFFECTS.get(key)
    return bool(entry and getattr(entry[1], "needs_history", False))


def recommended_seconds(key: str) -> float:
    return EFFECTS.get(key, EFFECTS["matrix"])[2]
