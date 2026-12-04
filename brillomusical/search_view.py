"""Vista de búsqueda de la hoja de Estela: campo de texto + lista de canciones pintada con QPainter.

Solo el QLineEdit es un widget (hijo de la ventana). El resto se pinta en `draw`. Sin red ni hilos aquí:
`query_cb(text, token)` lanza la búsqueda fuera y el resultado vuelve por `set_results` / `set_error`.
"""
from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainterPath, QPalette, QPen, QPixmap

from . import ui

DEBOUNCE_MS, MIN_CHARS = 350, 2
BAR_H, FIELD_H, ROW_H, THUMB = 52, 36, 56, 40
FIELD_BG = QColor(29, 29, 34)  # opaco a propósito: el padre es WA_OPAQUE_PAINT_EVENT (un fondo translúcido se acumularía)
GUTTER, PAD_BOTTOM, FADE_H = 32, 12, 24  # gutter único de la hoja
STAGGER, STAGGER_MAX, ENTER_T, XFADE_T, THUMB_T = 0.035, 6, 0.22, 0.12, 0.15
WAIT_THUMBS = 6.0  # s que se siguen pidiendo fotogramas esperando miniaturas que no llegan


class SearchView(QObject):
    def __init__(self, edit, query_cb, play_cb, thumb_fn):
        super().__init__(edit)
        self.edit, self.query_cb, self.play_cb, self.thumb_fn = edit, query_cb, play_cb, thumb_fn
        self.token = 0
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(DEBOUNCE_MS)
        self.timer.timeout.connect(self._fire)
        edit.setPlaceholderText("Busca una canción, artista o álbum")
        edit.setFont(ui.font(15))
        edit.setFrame(False)
        edit.setStyleSheet(f"QLineEdit{{background:rgb(29,29,34);color:white;border:none;padding:0 4px;"
                           f"selection-background-color:rgba(255,255,255,70);}}")
        pal = edit.palette()
        pal.setColor(QPalette.PlaceholderText, ui.TEXT_3)
        edit.setPalette(pal)
        edit.textChanged.connect(self._changed)
        edit.installEventFilter(self)
        edit.hide()
        self.reset()

    # --- estado ---
    def reset(self):
        """Todo cerrado y vacío al momento (suelta miniaturas)."""
        self.timer.stop()
        self.token += 1
        self.edit.blockSignals(True)
        self.edit.clear()
        self.edit.blockSignals(False)
        self.edit.hide()
        self.text, self.state = "", "idle"  # idle | busy | ok | empty | error
        self.results, self.prev = [], []
        self.t0, self.first, self.scroll, self.sel = 0.0, True, 0.0, 0
        self.pix, self.seen = {}, {}
        self.anims, self.last, self.mouse = ui.Anims(), None, None
        self._retry, self._busy_until = QRectF(), 0.0

    def focus(self):
        self.edit.show()
        self.edit.setFocus()

    def blur(self):
        self.edit.clearFocus()
        self.edit.hide()

    def _changed(self, _=None):
        self.token += 1  # lo que llegue de consultas anteriores se descarta
        self.timer.stop()
        self.text = self.edit.text().strip()
        if len(self.text) < MIN_CHARS:
            self.state, self.results, self.prev, self.scroll = "idle", [], [], 0.0
        else:
            self.timer.start()

    def _fire(self):
        self.state = "busy"
        self._busy_until = 0.0
        self.query_cb(self.text, self.token)

    def _retry_now(self):
        self.token += 1
        self._fire()

    def set_results(self, token, cards):
        if token != self.token:
            return False
        self.first = not self.results  # escalonado solo si la lista estaba vacía; si no, fundido cruzado
        self.prev = self.results
        self.results, self.sel, self.scroll, self.t0 = list(cards), 0, 0.0, -1.0  # t0 real en el siguiente draw
        self.anims.clear("h")  # no acumular claves de filas de consultas anteriores
        self.state = "ok" if cards else "empty"
        return True

    def set_error(self, token, kind="offline"):
        if token == self.token:
            self.state, self.results, self.prev = "error", [], []

    # --- entrada ---
    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.KeyPress and obj is getattr(self, "edit", None) and self.results:
            k = ev.key()
            if k in (Qt.Key_Up, Qt.Key_Down):
                self.sel = max(0, min(len(self.results) - 1, self.sel + (1 if k == Qt.Key_Down else -1)))
                self.mouse = None
                self._reveal()
                return True
            if k in (Qt.Key_Return, Qt.Key_Enter):
                self.play_cb(self.results[self.sel])
                return True
        return False

    def _area(self, rect):
        return QRectF(rect.x(), rect.y() + BAR_H + 4, rect.width(), rect.height() - BAR_H - 4)

    def _reveal(self):
        """Desplaza para que la fila seleccionada quede a la vista."""
        h = self._h - BAR_H - 4
        top, bot = self.sel * ROW_H, (self.sel + 1) * ROW_H
        if top < self.scroll:
            self.scroll = top
        elif bot > self.scroll + h:
            self.scroll = bot - h

    def _row_at(self, x, y):
        if self._rect is None or not self.results or self.state not in ("ok", "busy"):
            return None
        a = self._area(self._rect)
        if not a.contains(x, y):
            return None
        i = int((y - a.y() + self.scroll) // ROW_H)
        return i if 0 <= i < len(self.results) else None

    def move(self, x, y):
        self.mouse = (x, y)
        i = self._row_at(x, y)
        if i is not None:
            self.sel = i

    def press(self, x, y):
        if self.state == "error" and self._retry.contains(x, y):
            self._retry_now()
            return None
        i = self._row_at(x, y)
        if i is None:
            return None
        self.play_cb(self.results[i])
        return "close"

    def release(self, x, y):
        pass

    def wheel(self, dy):
        """dy como angleDelta (120 por muesca): arriba = positivo."""
        maxs = max(0.0, len(self.results) * ROW_H + PAD_BOTTOM - (self._h - BAR_H - 4))
        self.scroll = max(0.0, min(maxs, self.scroll - dy * 0.5))

    def busy(self, now):
        if self.state == "busy" or self.timer.isActive():
            return True
        if self.t0 < 0 or now - self.t0 < ENTER_T + STAGGER * STAGGER_MAX + 0.05:
            return bool(self.results)
        return self.anims.busy() or (bool(self.results) and now < self._busy_until and self._missing)

    # --- pintado ---
    _rect, _h, _missing = None, 0.0, False

    def draw(self, p, rect, look, now):
        dt = min(0.1, now - self.last) if self.last is not None else 0.016
        self.last, self._rect, self._h = now, QRectF(rect), rect.height()
        if self.t0 < 0:
            self.t0 = now
            self._busy_until = now + WAIT_THUMBS
        self._bar(p, rect, look)
        area = self._area(rect)
        p.save()
        p.setClipRect(area)
        if self.state == "ok" or (self.state == "busy" and self.results):
            self._rows(p, area, look, now, dt)
        else:
            self._message(p, area, look, now)
        if self.results and self.state in ("ok", "busy"):  # difumina la última fila cortada
            g = QLinearGradient(0, area.bottom() - FADE_H, 0, area.bottom())
            g.setColorAt(0, QColor(14, 14, 18, 0))
            g.setColorAt(1, QColor(14, 14, 18, 235))
            p.fillRect(QRectF(area.x(), area.bottom() - FADE_H, area.width(), FADE_H), g)
        p.restore()

    def _bar(self, p, rect, look):
        field = QRectF(rect.x() + GUTTER, rect.y() + (BAR_H - FIELD_H) / 2, rect.width() - 2 * GUTTER, FIELD_H)
        p.setPen(Qt.NoPen)
        p.setBrush(FIELD_BG)
        p.drawRoundedRect(field, ui.R_CARD, ui.R_CARD)
        ui.glyph(p, QRectF(field.x() + 4, field.y(), 36, FIELD_H), "search", 16, ui.alpha(ui.WHITE, 0.6))
        self.edit.setGeometry(round(field.x() + 40), round(field.y() + 2), round(field.width() - 52), FIELD_H - 4)
        if not self.edit.isVisible():
            self.edit.show()
        if self.edit.hasFocus():
            p.setBrush(Qt.NoBrush)  # único borde: el de foco
            p.setPen(QPen(ui.alpha(look.accent, 0.55), 1.5))
            p.drawRoundedRect(field.adjusted(0.75, 0.75, -0.75, -0.75), ui.R_CARD, ui.R_CARD)
        p.setPen(ui.alpha(ui.WHITE, 0.08))
        p.drawLine(QPointF(rect.x(), rect.y() + BAR_H), QPointF(rect.right(), rect.y() + BAR_H))

    def _message(self, p, area, look, now):
        txt = {"idle": "Escribe para buscar en YouTube Music", "busy": "Buscando…",
               "empty": f"No encontré nada con «{self.text}». Prueba con otro nombre.",
               "error": "Sin conexión. Revisa internet e inténtalo de nuevo."}[self.state]
        a = 0.6
        if self.state == "busy" and not look.light:
            import math
            a = 0.45 + 0.15 * math.sin(now * 5)
        cy = area.center().y() - (24 if self.state == "error" else 0)
        ui.text(p, QRectF(area.x() + 16, cy - 20, area.width() - 32, 40), txt, 14,
                ui.alpha(ui.WHITE, a), QFont.DemiBold, Qt.AlignCenter)
        if self.state == "error":
            r = QRectF(area.center().x() - 60, cy + 24, 120, 36)
            self._retry = r
            hov = self.mouse is not None and r.contains(*self.mouse)
            h = self.anims.to("retry", 1.0 if hov else 0.0, 0.016, ui.HOVER_IN, curve="exp")
            p.setPen(Qt.NoPen)
            p.setBrush(ui.alpha(ui.WHITE, 0.10 + 0.06 * h))
            p.drawRoundedRect(r, ui.R_CHIP, ui.R_CHIP)
            ui.text(p, r, "Reintentar", 13, ui.TEXT, QFont.DemiBold, Qt.AlignCenter)

    def _pixmap(self, url, now):
        """(QPixmap|None, alfa 0..1) de la miniatura; la crea una vez a 40 px (x2 para pantallas densas)."""
        pm = self.pix.get(url)
        if pm is None:
            img = self.thumb_fn(url) if url else None
            if img is None or img.isNull():
                return None, 0.0
            s = THUMB * 2
            side = min(img.width(), img.height())  # recorte cuadrado centrado
            img = img.copy((img.width() - side) // 2, (img.height() - side) // 2, side, side)
            pm = self.pix[url] = QPixmap.fromImage(img.scaled(s, s, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
            self.seen[url] = now
        return pm, ui.ease((now - self.seen[url]) / (0.1 if self._light else THUMB_T))

    _light = False

    def _rows(self, p, area, look, now, dt):
        self._light = look.light
        x = now - self.t0
        xf = 1.0 if self.first else ui.ease(x / (0.1 if look.light else XFADE_T))
        if not self.first and xf < 1 and self.prev:
            self._list(p, area, look, now, dt, self.prev, 1 - xf, 0.0, False)
        self._list(p, area, look, now, dt, self.results, xf if not self.first else 1.0, x, self.first and not look.light)

    def _list(self, p, area, look, now, dt, items, opacity, x, stagger):
        left, right = area.x() + GUTTER - 8, area.right() - GUTTER + 8  # hover sangra 8 px; el contenido sigue en el gutter
        missing = False
        first = max(0, int(self.scroll // ROW_H))
        for i in range(first, min(len(items), first + int(area.height() // ROW_H) + 2)):
            y = area.y() + i * ROW_H - self.scroll
            o, dy = opacity, 0.0
            if stagger:
                k = ui.ease((x - min(i, STAGGER_MAX - 1) * STAGGER) / ENTER_T)
                o, dy = k, 8 * (1 - k)
            if o <= 0.003:
                continue
            c = items[i]
            row = QRectF(left, y + dy, right - left, ROW_H)
            p.save()
            p.setOpacity(o)
            if items is self.results:
                on = i == self.sel
                h = self.anims.to(f"h{i}", 1.0 if on else 0.0, dt, ui.HOVER_IN if on else ui.HOVER_OUT, curve="exp")
                ui.hover_bg(p, row, ui.R_CHIP, h)
                if on and self.edit.hasFocus() is False and self.mouse is None:
                    ui.focus_ring(p, row, ui.R_CHIP, look)
            self._thumb_at(p, QRectF(row.x() + 8, row.y() + 8, THUMB, THUMB), c.get("thumb", ""), now)
            tx = row.x() + 8 + THUMB + 12
            tw = row.right() - tx - 12 - 56
            ui.text(p, QRectF(tx, row.y() + 9, tw, 20), c["title"], 14, ui.TEXT, QFont.DemiBold)
            ui.text(p, QRectF(tx, row.y() + 29, tw, 18), c["artist"], 12, ui.TEXT_2)
            if c["dur"]:
                ui.text(p, QRectF(row.right() - 8 - 52, row.y(), 52, ROW_H), ui.fmt_time(c["dur"]), 12, ui.TEXT_3,
                        500, Qt.AlignRight | Qt.AlignVCenter, tabular=True)
            p.restore()
            missing = missing or c.get("thumb", "") not in self.pix
        self._missing = missing

    def _thumb_at(self, p, r, url, now):
        path = QPainterPath()
        path.addRoundedRect(r, 6, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(ui.alpha(ui.WHITE, 0.08))  # marcador neutro mientras llega la portada
        p.drawPath(path)
        pm, a = self._pixmap(url, now)
        if pm is not None:
            p.save()
            p.setClipPath(path, Qt.IntersectClip)  # intersecar: reemplazar saltaba el recorte de la lista
            p.setOpacity(p.opacity() * a)
            p.drawPixmap(r.toRect(), pm)
            p.restore()
