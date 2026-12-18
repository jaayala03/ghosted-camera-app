"""Retro video game effects.

- Game Over: you pixelate into 8-bit blocks that collapse; "GAME OVER" and a "CONTINUE?" countdown.
- Falling blocks: you break into four-cell pieces that fall, stack and clear line by line.
"""
from __future__ import annotations

import cv2
import numpy as np

from ..i18n import register, tr
from .base import Effect, blend, person_box, smooth
from .overlay import pixelate, text

register({"PLAYER 1 READY!": "¡JUGADOR 1 LISTO!", "CONTINUE?": "¿CONTINUAR?"})

PIXEL_FONT = "Consolas"


def _poster(img: np.ndarray) -> np.ndarray:
    return ((img // 48) * 48 + 24).astype(np.uint8)


class GameOverEffect(Effect):
    key = "gameover"
    name = "Game Over"

    def roi_for(self, mask):
        H, W = mask.shape
        return 0, H, 0, W  # the text covers the whole screen

    def on_start(self, mask):
        H, W = mask.shape
        b = person_box(mask, 0.4)
        ph = (b[1] - b[0]) if b else H * 0.6
        self.bs = int(np.clip(ph / 16, 10, 30))
        self.cells = None

    def _build(self, frame, mask):
        H, W = mask.shape
        bs = self.bs
        gw, gh = W // bs, H // bs
        small = cv2.resize(frame[: gh * bs, : gw * bs], (gw, gh), interpolation=cv2.INTER_AREA)
        sm = cv2.resize(mask[: gh * bs, : gw * bs], (gw, gh), interpolation=cv2.INTER_AREA)
        ys, xs = np.nonzero(sm > 0.5)
        n = len(ys)
        col = _poster(small[ys, xs])
        rows = max(1, gh)
        # The bottom ones fall first; a bit of randomness so it crumbles.
        delay = 0.34 + 0.2 * self.rng.random(n) + 0.14 * (ys / rows)
        self.cells = (ys, xs, col, delay.astype(np.float32))

    def _draw_cells(self, out, pe):
        H, W = out.shape[:2]
        bs = self.bs
        ys, xs, col, delay = self.cells
        k = np.clip((pe - delay) / np.maximum(0.05, 0.88 - delay), 0, 1) ** 2
        off = (H * 1.2 * k).astype(int)
        y0 = ys * bs + off
        dark = (col.astype(np.float32) * 0.55).astype(np.uint8)
        for i in np.nonzero(y0 < H)[0]:
            x, y = int(xs[i] * bs), int(y0[i])
            cv2.rectangle(out, (x, y), (x + bs - 1, y + bs - 1), col[i].tolist(), -1)
            cv2.rectangle(out, (x, y + bs - 4), (x + bs - 1, y + bs - 1), dark[i].tolist(), -1)  # 8-bit shadow
        return out

    def _game_over(self, out, opacity, continue_n=None):
        H, W = out.shape[:2]
        px = int(H * 0.14)
        text(out, "GAME OVER", px, W // 2, int(H * 0.36), (40, 40, 235), opacity, family=PIXEL_FONT, pixel=6, shadow=6)
        if continue_n is not None:
            s = f"{tr('CONTINUE?')} {continue_n}"
            text(out, s, int(H * 0.06), W // 2, int(H * 0.52), (90, 235, 255), opacity, family=PIXEL_FONT, pixel=4, shadow=4)

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:  # off camera: GAME OVER and countdown
            if not self.away:
                return bg
            tg = self.t - self.duration
            op = 1.0 - float(smooth(10.0, 11.0, tg))
            if op <= 0.01:
                return bg
            out = bg.copy()
            self._game_over(out, op, max(0, 9 - int(tg)) if tg < 10.0 else None)
            return out
        pe = p if self.mode == "out" else 1.0 - p
        out = bg.copy()
        if pe < 0.32:  # progressive pixelation
            q = float(smooth(0.0, 0.3, pe))
            b = max(1, int(round(1 + (self.bs - 1) * q)))
            pix = pixelate(frame, b)
            pm = pixelate(mask, b)
            if b > 3:
                pm = (pm > 0.5).astype(np.float32)
                pix = cv2.addWeighted(pix, 1 - q, _poster(pix), q, 0)
            out = blend(out, pix, pm)
        else:
            if self.cells is None:
                self._build(frame, mask)
            self._draw_cells(out, pe)
        if self.mode == "out":
            self._game_over(out, float(smooth(0.8, 0.92, pe)))
        else:
            op = float(smooth(0.0, 0.08, p) * (1.0 - smooth(0.38, 0.48, p)))
            text(out, tr("PLAYER 1 READY!"), int(out.shape[0] * 0.08), out.shape[1] // 2, int(out.shape[0] * 0.36),
                 (90, 235, 255), op, family=PIXEL_FONT, pixel=5, shadow=5)
        return out


# ---------------------------------------------------------------------- blocks
PALETTE = [(230, 220, 40), (40, 220, 245), (200, 70, 175), (70, 205, 80), (70, 70, 235), (225, 120, 40), (40, 150, 250)]


class BlocksEffect(Effect):
    key = "blocks"
    name = "Bloques que caen"
    pad_x = 0.45
    pad_top = 0.1

    def on_start(self, mask):
        h, w = mask.shape
        b = person_box(mask, 0.4)
        ph = (b[1] - b[0]) if b else h * 0.6
        c = int(np.clip(ph / 13, 16, 36))
        self.c = c
        gh, gw = h // c, w // c
        occ = cv2.resize(mask[: gh * c, : gw * c], (gw, gh), interpolation=cv2.INTER_AREA) > 0.45
        rng = self.rng
        pid = -np.ones((gh, gw), np.int32)
        cells = list(zip(*np.nonzero(occ)))
        rng.shuffle(cells)
        pieces: list[list[tuple[int, int]]] = []
        for r, col in cells:
            if pid[r, col] >= 0:
                continue
            k = len(pieces)
            piece = [(r, col)]
            pid[r, col] = k
            while len(piece) < 4:  # grows randomly up to 4 cells (like the classic pieces)
                opts = [(rr + dr, cc + dc) for rr, cc in piece for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                        if 0 <= rr + dr < gh and 0 <= cc + dc < gw and occ[rr + dr, cc + dc] and pid[rr + dr, cc + dc] < 0]
                if not opts:
                    break
                nr, nc = opts[int(rng.integers(0, len(opts)))]
                pid[nr, nc] = k
                piece.append((nr, nc))
            pieces.append(piece)
        # Stacking: from the lowest piece to the highest, each one falls until it touches the pile.
        top = np.full(gw, gh, np.int32)
        order = sorted(range(len(pieces)), key=lambda i: -max(r for r, _ in pieces[i]))
        drop = np.zeros(len(pieces), np.int32)
        for i in order:
            d = min(int(top[cc]) - 1 - max(r for r, c2 in pieces[i] if c2 == cc) for _, cc in pieces[i])
            drop[i] = max(0, d)
            for r, cc in pieces[i]:
                top[cc] = min(top[cc], r + drop[i])
        n = max(1, len(order))
        start = np.zeros(len(pieces), np.float32)
        for k, i in enumerate(order):
            start[i] = 0.06 + 0.16 * k / max(1, n - 1)  # first the pieces settle
        self.pieces, self.drop, self.t0 = pieces, drop, start
        self.color = [PALETTE[int(rng.integers(0, len(PALETTE)))] for _ in pieces]
        # Then the bottom row clears, everything drops one row, and so on until empty (cascade).
        rows = sorted({r + int(drop[i]) for i, pc in enumerate(pieces) for r, _ in pc}, reverse=True)
        self.rows = rows
        self.clear_t = np.array([0.34 + 0.58 * k / max(1, len(rows) - 1) for k in range(len(rows))], np.float32)
        self.row_idx = {r: k for k, r in enumerate(rows)}
        self.tiles = None

    def _tiles(self, frame):
        c = self.c
        tiles = []
        for i, pc in enumerate(self.pieces):
            col = np.array(self.color[i], np.float32)
            for r, cc in pc:
                patch = frame[r * c : (r + 1) * c, cc * c : (cc + 1) * c].astype(np.float32)
                if patch.shape[:2] != (c, c):
                    patch = cv2.resize(patch, (c, c))
                t = patch * 0.62 + col * 0.38
                e = max(2, c // 8)
                t[:e] += 70
                t[:, :e] += 50
                t[-e:] *= 0.55
                t[:, -e:] *= 0.6
                t[0], t[:, 0], t[-1], t[:, -1] = 20, 20, 20, 20
                tiles.append((i, r, cc, np.clip(t, 0, 255).astype(np.uint8)))
        self.tiles = tiles

    def draw(self, frame, mask, bg, dt, p):
        if self.mode is None:
            return bg
        pe = p if self.mode == "out" else 1.0 - p
        if self.tiles is None:
            self._tiles(frame)
        h, w = mask.shape
        c = self.c
        out = bg.copy()
        ca = float(smooth(0.0, 0.06, pe))
        white = None
        # Rows already cleared (with a small animated drop of what is above).
        fall = float(np.sum(smooth(self.clear_t, self.clear_t + 0.025, pe))) if len(self.rows) else 0.0
        gap = max((r for r in self.rows), default=0)  # lowest row of the pile
        flash_w = 0.5 * float(np.min(np.diff(self.clear_t))) if len(self.rows) > 1 else 0.03
        for i, r, cc, tile in self.tiles:
            q = float(np.clip((pe - self.t0[i]) / 0.08, 0, 1)) ** 2
            settled = r + int(self.drop[i])
            k = self.row_idx[settled]
            tc = float(self.clear_t[k])
            if pe >= tc:
                continue  # cleared line
            # Each row drops as many rows as have been cleared; never below the floor of the pile.
            target = settled + min(fall, gap - settled + k)
            rr = (r + self.drop[i] * q) if q < 1.0 else target
            y, x = int(rr * c), cc * c
            if y + c > h or x + c > w:
                continue
            if pe > tc - flash_w and fall >= k - 0.01:  # flash before clearing
                if white is None:
                    white = np.full((c, c, 3), 255, np.uint8)
                out[y : y + c, x : x + c] = white
            else:
                out[y : y + c, x : x + c] = tile
        if ca < 1.0:
            out = blend(out, frame, mask * (1.0 - ca))
        return out
