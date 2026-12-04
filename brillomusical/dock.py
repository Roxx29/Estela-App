"""Dock de reproducción de Estela: barra de vidrio abajo con progreso arrastrable, volumen y botones.

Se pinta con QPainter dentro de LyricsWindow (sin widgets) usando el kit de ui.py. Aparece "con intención"
(ratón quieto en el borde inferior) y se oculta solo. Las salidas son callbacks; nunca toca la ventana.
Geometría y decisiones (layout, enabled, pulse, next_repeat) son funciones puras para poder probarlas.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QLinearGradient, QPainterPath, QPen, QRadialGradient

from . import ui

MAX_W, H, MARGIN = 640.0, 72.0, 24.0
ROW_Y = 28.0  # centro de la fila de botones
EDGE = 10.0
VOL_W = 72.0
INTENT_T, LEAVE_T, OPT_T, SEEK_T = 0.15, 0.7, 1.0, 1.2  # ratón quieto, espera al salir, optimista, pomo tras soltar (s)
VOL_FOLD = 0.6  # el volumen se pliega 600 ms después de salir
SHOW_T, HIDE_T, SLIDE = 0.24, 0.16, 20.0
NOTICE_EXT = "Esto solo funciona con el YouTube Music de Estela. Ábrelo desde Cuenta > Abrir YouTube Music."
NOTICE_LOGIN = "Inicia sesión con Google para guardar tus Me gusta."
NOTICE_AD = "Hay un anuncio sonando: espera a que termine."
CLICKABLE = ("prev", "play", "next", "like", "shuffle", "repeat", "vol", "vslider", "search", "menu", "bar")


# --- geometría y reglas puras ---
def dock_w(w):
    return max(0.0, min(MAX_W, w - 32.0))


def dock_rect(w, h):
    dw = dock_w(w)
    return QRectF((w - dw) / 2, h - MARGIN - H, dw, H)


def in_zone(y, h):
    """¿El ratón está en la franja que pide el dock? (último ~6 % del alto, mínimo 8 px)."""
    return y >= h - max(8.0, 0.06 * h)


def layout(w, vol_t=0.0):
    """{nombre: QRectF} en coordenadas del dock. Lo que no cabe en ventanas estrechas se omite."""
    W = dock_w(w)
    mid = W / 2

    def box(cx, wd=28.0):
        return QRectF(cx - wd / 2, ROW_Y - 16, wd, 32)

    L = {"cover": QRectF(14, 6, 44, 44), "prev": box(mid - 36), "play": QRectF(mid - 22, ROW_Y - 22, 44, 44),
         "next": box(mid + 36), "menu": box(W - EDGE - 14), "search": box(W - EDGE - 42),
         "div": QRectF(W - EDGE - 62, ROW_Y - 10, 1, 20), "vol": box(W - EDGE - 82)}
    limit = mid + 51  # no pisar los botones del centro
    left = L["vol"].left()
    if left < limit:  # ventana muy estrecha: sin volumen
        del L["vol"]
        left = limit
    vt = max(0.0, min(1.0, vol_t))
    if "vol" in L and left - 4 - VOL_W >= limit:  # el deslizador se abre hacia la izquierda sin mover el icono
        sl = QRectF(left - 4 * vt - VOL_W * vt, ROW_Y - 12, VOL_W * vt, 24)
        L["vslider"] = sl
        left = sl.left()
    for name in ("repeat", "shuffle", "like"):
        if left - 30 < limit:
            break
        L[name] = box(left - 16)
        left -= 28
    right = min(L["prev"].left(), left if "like" in L else 1e9) - 8
    if right - 66 >= 40:
        L["text"] = QRectF(66, 8, right - 66, 40)
    L["tl"] = QRectF(20, 52, 34, 16)
    L["tr"] = QRectF(W - 54, 52, 34, 16)
    L["bar"] = QRectF(58, 50, max(0.0, W - 116), 20)  # zona sensible; la línea va en su centro (inset >= 20 px)
    return L


def hit_name(x, y, w, vol_t=0.0):
    """Nombre del control bajo el punto (coordenadas del dock) o None."""
    L = layout(w, vol_t)
    for n in CLICKABLE:
        if n in L and L[n].contains(x, y):
            return n
    return None


def enabled(name, st):
    """(disponible, aviso) de un botón según fuente, sesión y anuncio. `st` es el estado del fotograma."""
    snap = st.get("snap") or {}
    ad = bool(snap.get("ad"))
    ytm = st.get("source") == "ytm"
    if name in ("like", "shuffle", "repeat"):
        if not ytm:
            return False, NOTICE_EXT
        if ad:
            return False, NOTICE_AD
        if name == "like" and not st.get("logged"):
            return False, NOTICE_LOGIN
    if name == "next" and ad:
        return False, NOTICE_AD
    if name == "bar" and (ad or not snap.get("duration")):
        return False, None  # sin aviso: es un gesto continuo
    return True, None


def next_repeat(v):
    return {"NONE": "ALL", "ALL": "ONE"}.get(v, "NONE")


def _noop(*_):
    pass


class Dock:
    def __init__(self, control=_noop, seek=_noop, volume=_noop, like=_noop, shuffle=_noop, repeat=_noop,
                 search=_noop, menu=_noop, notice=_noop):
        self.cb = {"control": control, "seek": seek, "volume": volume, "like": like, "shuffle": shuffle,
                   "repeat": repeat, "search": search, "menu": menu, "notice": notice}
        self.anims = ui.Anims()
        self.reset()

    def reset(self):
        """Todo cerrado al momento (ventana oculta o minimizada)."""
        self.opened = False
        self.zone_since = self.last_in = self.last_draw = self.vol_last = None
        self.zone_pos = (0.0, 0.0)
        self.hover = self.pressed = None
        self.drag = None  # "bar" | "vslider"
        self.drag_val = 0.0
        self.hold = {}  # lo optimista: clave -> (valor, hasta)
        self.st = {}
        self.blocked = False
        self.show = self.vt = 0.0
        self.fade = 1.0
        self.last_vol, self.mute_from = None, 50
        self.anims.clear()

    # --- visibilidad ---
    @property
    def visible(self):
        return self.show > 0.0

    @property
    def near(self):
        """Quiere estar abierto (para ocultar el cursor y dar prioridad al ratón)."""
        return self.opened or self.drag is not None

    def _update(self, now):
        """Abre/cierra con los temporizadores de intención."""
        if self.drag:
            self.last_in = now
        if not self.opened:
            if self.zone_since is not None and now - self.zone_since >= INTENT_T and not self.blocked:
                self.opened, self.last_in = True, now
        elif self.last_in is not None and now - self.last_in >= LEAVE_T and not self.blocked:
            self.opened = False
        if self.hover in ("vol", "vslider") or self.drag == "vslider":
            self.vol_last = now

    def move(self, x, y, w, h, now, block=False):
        """block: otra superficie (hoja, rueda) tiene el ratón: no abre, y si ya está abierto, no se cierra."""
        self.blocked = block
        r = dock_rect(w, h)
        over_dock = self.show > 0.3 and r.adjusted(-8, -8, 8, 8).contains(x, y)
        zone = in_zone(y, h) and not block
        if zone and (self.zone_since is None or abs(x - self.zone_pos[0]) + abs(y - self.zone_pos[1]) > 4):
            self.zone_since, self.zone_pos = now, (x, y)  # se movió: a esperar de nuevo (ratón quieto)
        elif not zone and not over_dock:
            self.zone_since = None
        if over_dock or zone or block:
            self.last_in = now
        if over_dock and not self.opened:
            self.opened = True  # el ratón vuelve a mitad de la salida: se reabre desde donde va
        lx, ly = x - r.x(), y - r.y()
        self.hover = hit_name(lx, ly, w, self.vt) if over_dock else None
        L = layout(w, self.vt)
        if self.drag == "bar":
            self.drag_val = self._frac(lx, L["bar"])
        elif self.drag == "vslider" and "vslider" in L:
            s = L["vslider"]
            self._set_vol(round(100 * max(0.0, min(1.0, (lx - s.left()) / max(1.0, s.width())))), now)
        self._update(now)

    @staticmethod
    def _frac(lx, bar):
        return max(0.0, min(1.0, (lx - bar.left() - 6) / max(1.0, bar.width() - 12)))

    def _vol_value(self, now):
        v = self.hold.get("vol")
        if v and now < v[1]:
            return v[0]
        vol = self.st.get("volume")
        return vol if vol is not None else (100 if self.last_vol is None else self.last_vol)

    def _set_vol(self, value, now):
        if self.hold.get("vol", (None,))[0] != value:
            self.cb["volume"](int(value))
        self.hold["vol"] = (int(value), now + OPT_T)
        self.last_vol = int(value)

    def _opt(self, key, real, now):
        v = self.hold.get(key)
        if v and now < v[1]:
            return v[0]
        return (real or "NONE") if key == "repeat" else real if key == "like" else bool(real)

    def press(self, x, y, w, h, now):
        """True si el dock lo gestiona (aunque sea un botón atenuado o el vacío del dock)."""
        self._update(now)
        r = dock_rect(w, h)
        if self.show < 0.5 or not r.contains(x, y):
            return False
        lx, ly = x - r.x(), y - r.y()
        name = hit_name(lx, ly, w, self.vt)
        self.last_in = now
        if name is None:
            return True
        ok, msg = enabled(name, self.st)
        if not ok:
            if msg:
                self.cb["notice"](msg)
            return True
        self.pressed = name
        ctl = self.st.get("ctl") or {}
        if name in ("prev", "play", "next"):
            self.cb["control"](name)
        elif name == "like":
            cur = self._opt("like", ctl.get("like"), now)
            self.hold["like"] = ("INDIFFERENT" if cur == "LIKE" else "LIKE", now + OPT_T)
            self.cb["like"]()
        elif name == "shuffle":
            self.hold["shuffle"] = (not self._opt("shuffle", ctl.get("shuffle"), now), now + OPT_T)
            self.cb["shuffle"]()
        elif name == "repeat":
            self.hold["repeat"] = (next_repeat(self._opt("repeat", ctl.get("repeat"), now)), now + OPT_T)
            self.cb["repeat"]()
        elif name == "search":
            self.cb["search"]()
        elif name == "menu":
            self.cb["menu"]()
        elif name == "vol":  # clic en el icono: silenciar / volver
            cur = self._vol_value(now)
            if cur > 0:
                self.mute_from = cur
            self._set_vol(0 if cur > 0 else self.mute_from, now)
        elif name == "bar":
            self.drag = "bar"
            self.drag_val = self._frac(lx, layout(w, self.vt)["bar"])
        elif name == "vslider":
            self.drag = "vslider"
            self.move(x, y, w, h, now)
        return True

    def release(self, x, y, w, h):
        if self.pressed == "like":
            self.anims.snap("heart", 1.25)  # al soltar el corazón salta a 1,25 y el muelle lo devuelve a 1,0
        if self.drag == "bar":
            dur = (self.st.get("snap") or {}).get("duration") or 0.0
            sec = self.drag_val * dur
            self.hold["seek"] = (sec, (self.last_draw or 0.0) + SEEK_T)
            self.cb["seek"](sec)
        self.drag = self.pressed = None

    def hit(self, x, y, w, h):
        return self.show > 0.5 and dock_rect(w, h).contains(x, y)

    def busy(self, now):
        pend = ((not self.opened and self.zone_since is not None)  # contando la intención
                or (self.opened and self.last_in is not None and now - self.last_in < LEAVE_T + 0.1)
                or (self.vol_last is not None and now - self.vol_last < VOL_FOLD + 0.1 and self.vt > 0)
                or any(until > now for _, until in self.hold.values()))
        return pend or self.anims.busy() or self.drag is not None

    # --- dibujo ---
    def draw(self, p, w, h, now, look, state):
        self.st = state
        self._update(now)
        dt = 0.0 if self.last_draw is None else min(0.1, now - self.last_draw)
        self.last_draw = now
        a = self.anims
        want = self.near
        self.show = a.to("show", 1.0 if want else 0.0, dt, ui.dur(SHOW_T if want else HIDE_T, look))  # "ease": duración exacta
        if self.show <= 0.0:
            return
        vol_open = self.drag == "vslider" or (self.vol_last is not None and now - self.vol_last < VOL_FOLD)
        self.vt = a.to("vol", 1.0 if vol_open and self.opened else 0.0, dt, ui.dur(0.16, look))
        r = dock_rect(w, h)
        L = layout(w, self.vt)
        fade = min(1.0, self.show / 0.6)  # el fundido termina al 60 % del recorrido
        self.fade = fade
        p.save()
        p.setOpacity(fade)
        p.translate(r.x(), r.y() + (0 if look.light else SLIDE * (1 - self.show)))
        ui.glass(p, QRectF(0, 0, r.width(), H), ui.R_DOCK, look)
        snap = state.get("snap") or {}
        self._left(p, L, look, state, snap)
        self._center(p, L, look, snap, dt)
        self._right(p, L, look, state, now, dt)
        self._progress(p, L, look, state, snap, now, dt)
        p.restore()

    def _dim(self, p, ok):
        p.setOpacity(self.fade * (1.0 if ok else 0.35))

    def _btn(self, p, L, name, glyph, state, color=ui.TEXT, scale=1.0, dt=0.0):
        """Icono sin caja con hover y pulsado; atenuado si no está disponible. Devuelve (rect, ok)."""
        rect, ok = L[name], enabled(name, state)[0]
        on = self.hover == name and ok
        hv = self.anims.to("h:" + name, 1.0 if on else 0.0, dt, ui.HOVER_IN if on else ui.HOVER_OUT, "exp")
        pr = self.anims.to("p:" + name, 1.0 if self.pressed == name else 0.0, dt, ui.PRESS_T, "exp")
        self._dim(p, ok)
        ui.hover_bg(p, QRectF(rect.center().x() - 16, rect.center().y() - 16, 32, 32), ui.R_CHIP, hv, pr)
        p.save()
        c = rect.center()
        s = ui.press_scale(pr) * scale
        p.translate(c)
        p.scale(s, s)
        p.translate(-c)
        ui.glyph(p, rect, glyph, 16, color)
        p.restore()
        p.setOpacity(self.fade)
        return rect, ok

    def _left(self, p, L, look, state, snap):
        c = L["cover"]
        path = QPainterPath()
        path.addRoundedRect(c, ui.R_CHIP, ui.R_CHIP)
        img = state.get("cover")
        if img is not None and not img.isNull():
            p.save()
            p.setClipPath(path)
            p.drawImage(c, img)
            p.restore()
        else:
            g = QLinearGradient(c.topLeft(), c.bottomRight())  # sin carátula: degradado neutro con acento arriba-izquierda
            g.setColorAt(0, ui.alpha(look.accent, 0.25))
            g.setColorAt(1, ui.alpha(ui.WHITE, 0.06))
            p.fillPath(path, g)
        if "text" in L:
            t = L["text"]
            ui.text(p, QRectF(t.x(), t.y(), t.width(), 20), snap.get("title") or "Nada suena", 14, ui.TEXT, 600)
            ui.text(p, QRectF(t.x(), t.y() + 20, t.width(), 18), snap.get("artist") or "", 12, ui.TEXT_2)

    def _center(self, p, L, look, snap, dt):
        self._btn(p, L, "prev", "prev", self.st, dt=dt)
        self._btn(p, L, "next", "next", self.st, dt=dt)
        c = L["play"].center()
        on = self.hover == "play"
        hv = self.anims.to("h:play", 1.0 if on else 0.0, dt, ui.HOVER_IN if on else ui.HOVER_OUT, "exp")
        pr = self.anims.to("p:play", 1.0 if self.pressed == "play" else 0.0, dt, ui.PRESS_T, "exp")
        if not look.light:  # halo de acento solo en Alta
            g = QRadialGradient(c, 34)
            g.setColorAt(0.6, ui.alpha(look.accent, 0.35 * (0.8 + 0.2 * hv)))
            g.setColorAt(1, ui.alpha(look.accent, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(c, 34, 34)
        s = ui.press_scale(pr) * (1 + 0.04 * hv)
        r = 22 * s
        p.setPen(Qt.NoPen)
        p.setBrush(look.accent)
        p.drawEllipse(c, r, r)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(ui.alpha(ui.WHITE, 0.20), 1))  # anillo interior
        p.drawEllipse(c, r - 1, r - 1)
        ui.play_icon(p, c, bool(snap.get("playing")), 18 * s, look.accent_text)

    def _right(self, p, L, look, state, now, dt):
        ctl = state.get("ctl") or {}
        if "like" in L:
            on = self._opt("like", ctl.get("like"), now) == "LIKE"
            goal = 0.88 if self.pressed == "like" else 1.0
            sc = self.anims.spring("heart", goal, dt, 520.0, 24.0)
            self._btn(p, L, "like", "heart_on" if on else "heart", state, ui.TEXT if on else ui.TEXT_2, sc, dt)
        if "shuffle" in L:
            on = self._opt("shuffle", ctl.get("shuffle"), now)
            rect, ok = self._btn(p, L, "shuffle", "shuffle", state, ui.TEXT if on else ui.TEXT_2, dt=dt)
            self._dot(p, rect, on, ok)
        if "repeat" in L:
            mode = self._opt("repeat", ctl.get("repeat"), now)
            rect, ok = self._btn(p, L, "repeat", "repeat_one" if mode == "ONE" else "repeat", state,
                                 ui.TEXT if mode != "NONE" else ui.TEXT_2, dt=dt)
            self._dot(p, rect, mode != "NONE", ok)
        vol = self._vol_value(now)
        self._btn(p, L, "vol", "mute" if vol == 0 else "volume_low" if vol < 40 else "volume", state,
                  ui.TEXT_2 if vol else ui.TEXT_3, dt=dt)
        if "vslider" in L and L["vslider"].width() > 6:
            p.setOpacity(self.fade * min(1.0, self.vt * 1.5))
            ui.slider(p, L["vslider"], vol / 100, 1.0 if self.drag == "vslider" else 0.0, look, 10)
            p.setOpacity(self.fade)
        p.fillRect(L["div"], ui.alpha(ui.WHITE, 0.14))
        self._btn(p, L, "search", "search", state, ui.TEXT_2, dt=dt)
        self._btn(p, L, "menu", "menu", state, ui.TEXT_2, dt=dt)

    def _dot(self, p, rect, on, ok):
        if on:
            p.setPen(Qt.NoPen)
            p.setBrush(ui.alpha(ui.WHITE, 0.9 if ok else 0.35))
            p.drawEllipse(QPointF(rect.center().x(), rect.bottom() - 3), 1.5, 1.5)

    def _progress(self, p, L, look, state, snap, now, dt):
        ok = enabled("bar", state)[0]
        dur = snap.get("duration") or 0.0
        real = state.get("pos") or 0.0
        hold = self.hold.get("seek")
        if hold and (now >= hold[1] or abs(real - hold[0]) < 1.5):  # ya llegó de vuelta (o pasó el tiempo)
            self.hold.pop("seek")
            hold = None
        pos = self.drag_val * dur if self.drag == "bar" else hold[0] if hold else real
        v = max(0.0, min(1.0, pos / dur)) if dur > 0 else 0.0
        on = (self.hover == "bar" or self.drag == "bar") and ok
        hv = self.anims.to("h:bar", 1.0 if on else 0.0, dt, ui.HOVER_IN if on else ui.HOVER_OUT, "exp")
        self._dim(p, ok)
        b = L["bar"]
        ui.slider(p, QRectF(b.left() + 6, b.top(), b.width() - 12, b.height()), v, hv, look, 12)
        ui.text(p, L["tl"], ui.fmt_time(pos), 11, ui.TEXT_3, 500, tabular=True)
        ui.text(p, L["tr"], ui.fmt_time(dur), 11, ui.TEXT_3, 500, Qt.AlignRight | Qt.AlignVCenter, tabular=True)
        p.setOpacity(self.fade)
