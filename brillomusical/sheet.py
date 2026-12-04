"""Hoja de Estela: panel de vidrio centrado con dos pestañas, Buscar y Menú.

Se pinta dentro de LyricsWindow (sin widgets, salvo el campo de texto del buscador). Al abrir se toma una instantánea
de la ventana y se difumina una sola vez; con la hoja asentada la letra de debajo no se repinta (se usa la
instantánea). Al cerrar se sueltan la instantánea y las miniaturas. Ligera: panel sólido, sin blur y fundido corto.
"""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor

from . import ui

W, H, BAR, PAD, SCRIM, TAB_W = 720.0, 520.0, 52.0, 32.0, 0.35, 88.0  # PAD: gutter único de 32 px
MENU_MIN, HEIGHT_T = 400.0, 0.24  # alto del Menú: cabecera + contenido (mín 400); transición de alto al cambiar de pestaña
CLOSE_T, LIGHT_T, SCRIM_IN, SCRIM_OUT = 0.14, 0.10, 0.20, 0.12
SWAP_OUT, SWAP_IN, SWAP_LAG = 0.10, 0.16, 0.06  # cambio de pestaña: sale 100 ms, entra 160 ms a los 60 ms
TABS = ("Buscar", "Menú")


class Sheet:
    def __init__(self, search, menu, edit, grab):
        """grab() -> QImage de la ventana sin hoja ni dock (la pide una vez al abrir)."""
        self.views, self.edit, self.grab = (search, menu), edit, grab
        self.tab, self.prev, self.t, self.goal, self.swap, self.scrim = 0, 0, 0.0, 0.0, 1.0, 0.0
        self.blur, self.light, self.last, self.dt, self.hover = None, False, None, 0.0, None
        self.anims = ui.Anims()
        self.h = self._h_goal = 0.0  # alto animado

    # --- estado ---
    @property
    def open(self):
        return self.goal > 0

    @property
    def visible(self):
        return self.t > 0 or self.goal > 0

    def frozen(self):
        """Asentada y con instantánea: la ventana no repinta la letra."""
        return self.goal > 0 and self.t >= 1 and self.blur is not None

    def _target_h(self, w, h):
        """Buscar 520; Menú = cabecera + contenido de su pestaña (mín 400), siempre <= 90 % de la ventana."""
        want = H
        ch = getattr(self.views[1], "content_height", None)
        if self.tab == 1 and ch is not None:
            want = max(MENU_MIN, BAR + 8 + ch(min(W, w * 0.9) - 2 * PAD) + PAD)
        return min(want, h * 0.9)

    def rect(self, w, h):
        sw, sh = min(W, w * 0.9), self.h if self.h else min(H, h * 0.9)
        return QRectF((w - sw) / 2, (h - sh) / 2, sw, sh)

    def show(self, tab, size, light):
        """Abre la hoja (o cambia de pestaña si ya está abierta)."""
        if not self.open:
            self.light, self.last = light, None
            if self.t == 0 and not light:  # cerrando a medias conserva su instantánea
                self.blur = ui.blur_of(self.grab(), size)
            self.tab = tab
            self.anims.snap("tab", tab)
            self.goal, self.swap = 1.0, 1.0
        elif tab != self.tab:
            self.prev, self.tab, self.swap = self.tab, tab, 0.0
        self.views[0].focus() if self.tab == 0 else self.views[0].blur()

    def close(self):
        self.goal = 0.0
        self.views[0].blur()

    def reset(self):
        """Ventana oculta o minimizada: todo cerrado al momento."""
        self.t = self.goal = self.scrim = self.h = 0.0
        self._free()

    def _free(self):
        self.blur, self.last, self.h = None, None, 0.0
        self.edit.hide()
        for v in self.views:
            v.reset()

    def busy(self, now):
        if not self.visible:
            return False
        return self.t != self.goal or self.swap < 1 or self.scrim != self.goal or abs(self.h - self._h_goal) > 0.5 or self.anims.busy() or self.views[self.tab].busy(now)

    # --- geometría de las pestañas ---
    def _tab_rects(self, r):
        return [QRectF(r.x() + PAD + i * (TAB_W + 4), r.y(), TAB_W, BAR) for i in range(len(TABS))]

    def _close_rect(self, r):
        return QRectF(r.right() - PAD - 32, r.y() + (BAR - 32) / 2, 32, 32)

    # --- ratón (px lógicos de la ventana; la hoja es modal) ---
    def move(self, x, y, w, h):
        r = self.rect(w, h)
        self.hover = next((i for i, tr in enumerate(self._tab_rects(r)) if tr.contains(x, y)), None)
        if self.hover is None and self._close_rect(r).contains(x, y):
            self.hover = "x"
        self.views[self.tab].move(x, y)

    def press(self, x, y, w, h):
        r = self.rect(w, h)
        if not r.contains(x, y):
            return self.close()  # clic fuera: cierra
        for i, tr in enumerate(self._tab_rects(r)):
            if tr.contains(x, y):
                return self.show(i, None, self.light)
        if self._close_rect(r).contains(x, y):
            return self.close()
        if y > r.y() + BAR and self.views[self.tab].press(x, y) == "close":
            self.close()

    def release(self, x, y):
        self.views[self.tab].release(x, y)

    def wheel(self, dy):
        """dy = angleDelta().y() (120 por muesca, + = hacia arriba). El buscador lo usa tal cual; el menú, en px hacia abajo."""
        self.views[self.tab].wheel(dy if self.tab == 0 else -dy / 120 * 48)

    def key(self, k):
        """Teclas de la pestaña Menú (flechas, Intro, Espacio); True si las gestiona. (El buscador usa su propio filtro.)"""
        if self.tab != 1 or k not in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right, Qt.Key_Return, Qt.Key_Enter,
                                      Qt.Key_Space):
            return False
        if self.views[1].key(k) == "close":
            self.close()
        return True

    # --- dibujo ---
    def _step(self, now):
        self.dt = 0.0 if self.last is None else min(0.1, now - self.last)
        self.last = now
        secs = LIGHT_T if self.light else (CLOSE_T if self.goal < self.t else ui.PANEL_T)
        self.t = ui.approach(self.t, self.goal, self.dt, secs)
        self.scrim = ui.approach(self.scrim, self.goal, self.dt, SCRIM_IN if self.goal else SCRIM_OUT)
        self.swap = min(1.0, self.swap + self.dt / (SWAP_LAG + SWAP_IN))
        if self.t == 0 and self.goal == 0:
            self._free()

    def draw(self, p, w, h, look, now):
        self._step(now)
        if not self.visible:
            return
        goal_h = self._h_goal = self._target_h(w, h)
        self.h = goal_h if not self.h or self.light or self.t < 1 and self.swap >= 1 else ui.smooth(
            self.h, goal_h, self.dt, HEIGHT_T)
        dt, e = self.dt, ui.ease(self.t)
        if self.frozen():
            p.drawPixmap(0, 0, self.blur)  # la ventana no ha pintado la letra: el fondo es la instantánea
        p.fillRect(QRectF(0, 0, w, h), ui.alpha(QColor(0, 0, 0), (0.55 if self.light else SCRIM) * ui.ease(self.scrim)))
        r = self.rect(w, h)
        p.save()
        if not self.light:  # glass SIEMPRE a su tamaño final (caché de sombra); la escala se aplica alrededor
            c = r.center()
            s = ui.lerp(0.96, 1.0, e) if self.goal else 1.0
            dy = 10 * (1 - e) if self.goal else -6 * (1 - e)  # entra subiendo 10 px; sale bajando 6
            p.translate(c.x(), c.y() + dy)
            p.scale(s, s)
            p.translate(-c.x(), -c.y())
        p.setOpacity(e)
        ui.glass(p, r, ui.R_SHEET, look, blur=self.blur, shadow=(40, 0.30, 16))
        # pestañas con subrayado deslizante
        a = self.anims.spring("tab", float(self.tab), dt)
        rects = self._tab_rects(r)
        for i, tr in enumerate(rects):
            hv = self.anims.to(f"h{i}", float(self.hover == i), dt, ui.HOVER_IN, "exp")
            on = 1.0 if i == self.tab else 0.0
            ui.text(p, tr, TABS[i], 15, ui.alpha(ui.WHITE, 0.55 + 0.37 * on + 0.08 * hv * (1 - on)), 600,
                    align=Qt.AlignCenter)
        cx = ui.lerp(rects[0].center().x(), rects[1].center().x(), max(0.0, min(1.0, a)))
        p.setPen(Qt.NoPen)
        p.setBrush(look.accent)
        p.drawRoundedRect(QRectF(cx - 14, r.y() + BAR - 2, 28, 2), 1, 1)
        cr = self._close_rect(r)
        hx = self.anims.to("hx", float(self.hover == "x"), dt, ui.HOVER_IN, "exp")
        ui.hover_bg(p, QRectF(cr.center().x() - 14, cr.center().y() - 14, 28, 28), 14, hx)  # hover circular de 28 px
        ui.glyph(p, cr, "close", 14, ui.TEXT_2)
        p.fillRect(QRectF(r.x() + PAD, r.y() + BAR, r.width() - 2 * PAD, 1), ui.alpha(ui.WHITE, 0.08))
        # contenido: al cambiar de pestaña la saliente se va (100 ms, 8 px) y la entrante llega solapada (160 ms)
        content = QRectF(r.x() + PAD, r.y() + BAR + 8, r.width() - 2 * PAD, r.height() - BAR - 8 - PAD)
        ts, sgn = self.swap * (SWAP_LAG + SWAP_IN), 1 if self.tab > self.prev else -1
        parts = [(self.tab, ui.ease((ts - SWAP_LAG) / SWAP_IN), 8 * sgn * (1 - ui.ease((ts - SWAP_LAG) / SWAP_IN)))]
        if self.swap < 1 and ts < SWAP_OUT:
            parts.insert(0, (self.prev, 1 - ui.ease(ts / SWAP_OUT), -8 * sgn * ui.ease(ts / SWAP_OUT)))
        for i, alpha, dx in parts:
            if alpha > 0.01 or self.swap >= 1:
                p.setOpacity(e * (alpha if self.swap < 1 else 1.0))
                p.save()
                p.translate(0 if self.light else dx, 0)
                self.views[i].draw(p, content, look, now)
                p.restore()
        if self.goal == 0 or self.tab != 0:
            self.edit.hide()  # el buscador lo muestra en cada draw: cerrando o en otra pestaña no
        p.restore()
