"""Vista del Menú de la hoja de Estela: el árbol del QMenu de la bandeja, pintado con el kit de ui.py.

Cuatro pestañas (Cuenta, Borde, Letra, App) en una barra segmentada. El árbol llega ya hecho (`tree_fn`) y se
pinta de forma genérica: check suelto = fila con interruptor; submenú de radios = sección + chips con indicador
deslizante (con 12 o más, rejilla alfabética y arriba los modos); submenú de botones = fila de botones; botón suelto = fila con chevron. Sin widgets: todo con QPainter.

Coordenadas en píxeles lógicos de la ventana. `wheel(dy)`: dy > 0 baja el contenido (px).
"""
import math
import re
import unicodedata

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPen

from . import ui

TABS = ("Cuenta", "Borde", "Letra", "App")
# Reparto por etiqueta (lo desconocido va a "App")
TAB_OF = {
    "Iniciar sesión con Google": 0, "Cerrar sesión de Google": 0, "Abrir YouTube Music": 0,
    "Ver tu playlist (extensión de Chrome)…": 0, "Controlar desde el móvil…": 0, "Escuchar juntos…": 0,
    "Brillo en los bordes": 1, "Efecto del borde": 1, "Destello en cada verso": 1,
    "Estilo de letra": 2, "Fondo de Nueva York": 2, "Transición entre estrofas": 2, "Fondo de la letra": 2,
    "Carátula": 2, "Sincronizar letra": 2,
    "Calidad": 3, "Animación de inicio": 3, "Pantalla completa": 3, "Atajos de teclado": 3, "Salir de Estela": 3,
}
DANGER = "Salir de Estela"
PAD, TABS_H, ROW_H, ROW_D, CHIP_H, BTN_H, GAP = 32, 44, 44, 56, 32, 36, 8  # PAD: gutter único de la hoja
GRID_AT, CELL_W = 12, 104  # desde cuántas opciones van en rejilla, y ancho mínimo de celda
MODES = ("Automático", "Loco")  # en la rejilla van aparte, arriba
RED = QColor(255, 138, 138, 235)
# descripción opcional bajo el título de la fila (12/400 al 60 %)
DESC = {
    "Iniciar sesión con Google": "Para guardar tus Me gusta y ver tus playlists.",
    "Cerrar sesión de Google": "Tu cuenta de Google sigue intacta; solo se cierra aquí.",
    "Abrir YouTube Music": "La ventana de YouTube Music de Estela.",
    "Ver tu playlist (extensión de Chrome)…": "Muestra en «Siguientes» la cola de tu navegador.",
    "Controlar desde el móvil…": "Cambia de canción desde tu teléfono.",
    "Escuchar juntos…": "Comparte lo que suena con alguien, a la vez.",
    "Brillo en los bordes": "Un halo del color de la portada.",
    "Destello en cada verso": "Un pulso de luz al empezar cada línea.",
    "Animación de inicio": "El saludo al abrir Estela.",
    "Pantalla completa": "La letra a toda la pantalla.",
    "Atajos de teclado": "Las teclas de la ventana de la letra.",
    "Salir de Estela": "Cierra la aplicación por completo.",
    "Portada HD (iTunes y Deezer)": "Busca la carátula en alta calidad.",
}
# iconos (Segoe MDL2) de la pestaña Cuenta, a 18 px
ICON = {"Iniciar sesión con Google": "", "Cerrar sesión de Google": "", "Abrir YouTube Music": "",
        "Ver tu playlist (extensión de Chrome)…": "", "Controlar desde el móvil…": "",
        "Escuchar juntos…": ""}
EMPTY = "No hay ajustes disponibles todavía."


def short(label):
    """Etiqueta para interruptores y chips: sin «…» ni paréntesis finales (esos solo en filas que abren algo)."""
    return re.sub(r"\s*\(.*\)\s*$", "", label.rstrip("… ")).strip() or label


def _abc(node):
    """Orden alfabético sin tildes (Cómic antes que Cubos)."""
    text = unicodedata.normalize("NFD", short(node["label"]))
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def split(tree):
    """Reparte los nodos del árbol en 4 listas (una por pestaña), por etiqueta y conservando el orden."""
    out = [[] for _ in TABS]
    for node in tree or []:
        out[TAB_OF.get(node.get("label", ""), 3)].append(node)
    return out


class MenuView:
    def __init__(self, tree_fn, trigger_fn):
        self.tree_fn, self.trigger_fn = tree_fn, trigger_fn
        self.look, self.rect = ui.Look(), None
        self.anims, self.tab = ui.Anims(), 0
        self._moving = False
        self.hover = self.down = self.focus = None  # id de hit, o ("tab", i)
        self.kb = False  # el foco solo se ve tras usar el teclado
        self.scur, self.sgoal, self.smax = [0.0] * 4, [0.0] * 4, 0.0
        self.ind, self.now, self.sw_t, self.old = {}, None, None, 0

    # --- estado ---
    def reset(self):
        self.anims, self.hover, self.down, self.focus, self.kb = ui.Anims(), None, None, None, False
        self.scur, self.sgoal, self.ind, self.now, self.sw_t, self._moving = [0.0] * 4, [0.0] * 4, {}, None, None, False

    def busy(self, now=None):
        return self.rect is not None and (self.anims.busy() or self.sw_t is not None or self._moving)

    def set_tab(self, i):
        if i != self.tab and 0 <= i < len(TABS):
            self.old, self.tab, self.focus = self.tab, i, None
            self.scur[i] = self.sgoal[i] = 0.0  # el scroll se reinicia sin animar
            self.sw_t = 0.0  # el fundido entre pestañas lo avanza draw()

    # --- maquetación (coordenadas locales: x desde el borde del rect, y desde bajo las pestañas, sin scroll) ---
    def _layout(self, width, tree=None, tab=None):
        """-> (elementos, alto). Elemento: dict t = sec|sw|btn|bt|chip, rect, label y, si se pulsa, id/kind/on/group."""
        nodes = split(self.tree_fn() if tree is None else tree)[self.tab if tab is None else tab]
        items, y, w = [], 12.0, width - 2 * PAD

        def row(t, node, y):
            lab = node["label"]
            h = ROW_D if lab in DESC else ROW_H
            items.append({"t": t, "rect": QRectF(PAD - 8, y, w + 16, h), "label": lab if t == "btn" else short(lab),
                          "desc": DESC.get(lab), "icon": ICON.get(lab), "id": node["id"], "kind": node["kind"],
                          "on": node.get("on", False), "top": t == "btn"})
            return y + h

        for node in nodes:
            if "items" not in node:  # suelto
                y = row("sw" if node["kind"] in ("check", "radio") else "btn", node, y) + 4
                continue
            subs = [n for n in node["items"] if "items" not in n]
            if not subs:  # sección sin filas: no se pinta su etiqueta
                continue
            y += 8
            items.append({"t": "sec", "rect": QRectF(PAD, y, w, 16), "label": node["label"].upper()})
            y += 16 + GAP
            radios = [n for n in subs if n["kind"] == "radio"]
            if len(radios) >= GRID_AT:
                current = next((short(n["label"]) for n in radios if n.get("on")), None)
                if current:
                    items[-1]["label"] += f"  ·  {current}"
                modes = [n for n in radios if short(n["label"]) in MODES]
                rest = sorted((n for n in radios if short(n["label"]) not in MODES), key=_abc)
                cols = max(2, int((w + GAP) // (CELL_W + GAP)))
                for row_nodes, per in ((modes, max(1, len(modes))), (rest, cols)):
                    cw = (w - GAP * (per - 1)) / per
                    for i, n in enumerate(row_nodes):
                        r, c = divmod(i, per)
                        items.append({"t": "chip", "rect": QRectF(PAD + c * (cw + GAP), y + r * (CHIP_H + GAP), cw, CHIP_H),
                                      "label": short(n["label"]), "id": n["id"], "kind": "radio",
                                      "on": n.get("on", False), "group": node["label"]})
                    if row_nodes:
                        y += -(-len(row_nodes) // per) * (CHIP_H + GAP) + 4
            elif radios:
                x, y0 = float(PAD), y
                for n in radios:
                    cw = ui.text_width(short(n["label"]), 13, 500) + 28
                    if x > PAD and x + cw > PAD + w:
                        x, y0 = float(PAD), y0 + CHIP_H + GAP
                    items.append({"t": "chip", "rect": QRectF(x, y0, cw, CHIP_H), "label": short(n["label"]), "id": n["id"],
                                  "kind": "radio", "on": n.get("on", False), "group": node["label"]})
                    x += cw + GAP
                y = y0 + CHIP_H + GAP
            btns = [n for n in subs if n["kind"] == "button"]
            if btns:
                cols = min(len(btns), 3)
                bw = (w - GAP * (cols - 1)) / cols
                for i, n in enumerate(btns):
                    r, c = divmod(i, cols)
                    items.append({"t": "bt", "rect": QRectF(PAD + c * (bw + GAP), y + r * (BTN_H + GAP), bw, BTN_H),
                                  "label": n["label"], "id": n["id"], "kind": "button", "on": False, "top": False})
                y += -(-len(btns) // cols) * (BTN_H + GAP)
            for n in subs:
                if n["kind"] == "check":
                    y = row("sw", n, y) + 4
            y += 8
        return items, y + 12

    def _local(self, x, y):
        """Ventana -> locales del contenido (con scroll) o None si cae fuera de la zona de contenido."""
        r = self.rect
        if r is None or not (r.left() <= x <= r.right() and r.top() + TABS_H <= y <= r.bottom()):
            return None
        return x - r.left(), y - r.top() - TABS_H + self.scur[self.tab]

    def _tab_at(self, x, y):
        r = self.rect
        if r is None or not (r.left() <= x <= r.right() and r.top() <= y < r.top() + TABS_H):
            return None
        for i, (x0, w) in enumerate(self._tab_spans()):
            if r.left() + x0 <= x < r.left() + x0 + w:
                return i
        return None

    @staticmethod
    def _tab_spans():
        """(x, ancho) de cada pestaña respecto al borde del rect: segmentos iguales y seguidos."""
        w = max(ui.text_width(name, 13, 600) for name in TABS) + 40
        return [(PAD + 3 + i * w, w) for i in range(len(TABS))]

    def content_height(self, width):
        """Alto que necesita el menú (barra de pestañas + la pestaña más alta), para que la hoja se ajuste."""
        tree = self.tree_fn()
        return TABS_H + max(self._layout(width, tree, i)[1] for i in range(len(TABS)))

    def _hit(self, x, y):
        loc = self._local(x, y)
        if loc is None:
            return None
        items, _ = self._layout(self.rect.width())
        for it in reversed(items):
            if "id" in it and it["rect"].contains(*loc):
                return it
        return None

    # --- entrada ---
    def move(self, x, y):
        self.kb = False
        t = self._tab_at(x, y)
        hit = self._hit(x, y)
        self.hover = ("tab", t) if t is not None else hit["id"] if hit else None

    def press(self, x, y):
        """Devuelve "close" si la acción pide cerrar la hoja; None en el resto."""
        self.kb = False
        t = self._tab_at(x, y)
        if t is not None:
            self.set_tab(t)
            return None
        hit = self._hit(x, y)
        return self._fire(hit) if hit else None

    def _fire(self, hit):
        self.down = hit["id"]
        self.trigger_fn(hit["id"])
        return "close" if hit.get("top") and hit["kind"] == "button" else None

    def release(self, x, y):
        self.down = None

    def wheel(self, dy):
        self.sgoal[self.tab] = max(0.0, min(self.smax, self.sgoal[self.tab] + dy))

    def key(self, k):
        """Teclado: flechas mueven el foco (pestañas y elementos), Intro/Espacio activan. -> "close" o None."""
        items, _ = self._layout(self.rect.width()) if self.rect else ([], 0)
        order = [("tab", i) for i in range(len(TABS))] + [it["id"] for it in items if "id" in it]
        if k in (Qt.Key_Down, Qt.Key_Right, Qt.Key_Up, Qt.Key_Left):
            step = 1 if k in (Qt.Key_Down, Qt.Key_Right) else -1
            i = order.index(self.focus) if self.focus in order else (-1 if step > 0 else 0)
            target = order[(i + step) % len(order)]
            cur = next((it for it in items if it.get("id") == self.focus and it["t"] == "chip"), None)
            if cur and k in (Qt.Key_Up, Qt.Key_Down):  # en la rejilla, arriba y abajo cambian de fila
                rows = [it for it in items if it["t"] == "chip" and it["group"] == cur["group"] and (it["rect"].top() - cur["rect"].top()) * step > 0]
                if rows:
                    target = min(rows, key=lambda it: (abs(it["rect"].top() - cur["rect"].top()),
                                                       abs(it["rect"].center().x() - cur["rect"].center().x())))["id"]
            self.focus, self.kb = target, True
            it = next((it for it in items if it.get("id") == self.focus), None)
            if it:  # que el elemento con foco quede a la vista
                top, view = self.sgoal[self.tab], self.rect.height() - TABS_H
                if it["rect"].top() < top:
                    self.sgoal[self.tab] = max(0.0, it["rect"].top() - 12)
                elif it["rect"].bottom() > top + view:
                    self.sgoal[self.tab] = min(self.smax, it["rect"].bottom() - view + 12)
        elif k in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space) and self.focus is not None:
            if isinstance(self.focus, tuple):
                self.set_tab(self.focus[1])
                self.focus = ("tab", self.tab)
            else:
                it = next((it for it in items if it.get("id") == self.focus), None)
                return self._fire(it) if it else None
        return None

    # --- pintado ---
    def draw(self, p, rect, look, now):
        self.look, self.rect = look, QRectF(rect)
        dt = 0.0 if self.now is None else max(0.0, min(0.05, now - self.now))
        self.now = now
        light, a, left, top = look.light, self.anims, rect.left(), rect.top()
        hov, prs = ui.dur(ui.HOVER_IN, look), ui.dur(ui.PRESS_T, look)
        tree = self.tree_fn()
        p.setRenderHint(p.RenderHint.Antialiasing)
        moving = False

        # barra segmentada: distinta de las pestañas de la hoja (subrayado) para que se lea la jerarquía
        spans = self._tab_spans()
        bar = QRectF(left + PAD, top + 2, spans[0][1] * len(TABS) + 6, 34)
        p.setPen(Qt.NoPen)
        p.setBrush(ui.alpha(ui.WHITE, 0.05))
        p.drawRoundedRect(bar, 11, 11)
        gx, tw = left + spans[self.tab][0], spans[self.tab][1]
        if light:
            a.snap("ux", gx), a.snap("uw", tw)
            ux, uw = gx, tw
        else:
            ux, uw = a.spring("ux", gx, dt), a.spring("uw", tw, dt)
        ux = max(bar.left() + 3, min(ux, bar.right() - 3 - uw))  # el rebote del muelle no se sale de la barra
        p.setPen(Qt.NoPen)
        p.setBrush(ui.alpha(ui.WHITE, 0.14))
        p.drawRoundedRect(QRectF(ux, top + 5, max(2.0, uw), 28), ui.R_CHIP, ui.R_CHIP)
        for i, (x0, w) in enumerate(spans):
            cell = QRectF(left + x0, top + 5, w, 28)
            h = a.to(("tab", i), 1.0 if self.hover == ("tab", i) else 0.0, dt, hov, "exp")
            ui.text(p, cell, TABS[i], 13, ui.alpha(ui.WHITE, 0.95 if i == self.tab else 0.62 + 0.20 * h),
                    600 if i == self.tab else 500, Qt.AlignCenter, elide=False)
            self._ring(p, cell, ui.R_CHIP, ("tab", i), dt)

        # scroll de la pestaña actual (suavizado exponencial)
        items, height = self._layout(rect.width(), tree)
        view, t = rect.height() - TABS_H, self.tab
        self.smax = max(0.0, height - view)
        self.sgoal[t] = max(0.0, min(self.smax, self.sgoal[t]))
        self.scur[t] += (self.sgoal[t] - self.scur[t]) * (1.0 if light else 1 - math.exp(-dt * 18))
        if abs(self.sgoal[t] - self.scur[t]) < 0.3:
            self.scur[t] = self.sgoal[t]
        moving |= self.scur[t] != self.sgoal[t]

        # cambio de pestaña: sale 100 ms (fundido + 8 px) y entra 160 ms, solapadas 40 ms; Ligera: fundido de 100 ms
        a_in, dy_in, old = 1.0, 0.0, None
        if self.sw_t is not None:
            self.sw_t += dt
            o, i = ui.dur(0.10, look), ui.dur(0.16, look)
            start = 0.0 if light else o - 0.04
            if self.sw_t >= start + i:
                self.sw_t = None
            else:
                eo, ei = ui.ease(self.sw_t / o), ui.ease((self.sw_t - start) / i)
                a_in, dy_in = ei, 0.0 if light else 8 * (1 - ei)
                if eo < 1 and self.old != t:
                    old = (self.old, 1 - eo, 0.0 if light else -8 * eo)
        p.save()
        p.setClipRect(QRectF(left, top + TABS_H, rect.width(), view))
        if old:
            oi, _ = self._layout(rect.width(), tree, old[0])
            self._paint(p, oi, rect, self.scur[old[0]], old[1], old[2], False, dt, old[0])
        moving |= self._paint(p, items, rect, self.scur[t], a_in, dy_in, True, dt, t)
        p.restore()
        if self.smax - self.scur[t] > 1:  # queda más abajo: se funde en vez de cortar por la mitad
            fade = QRectF(left, rect.bottom() - 32, rect.width() - 12, 32)
            g = QLinearGradient(fade.topLeft(), fade.bottomLeft())
            g.setColorAt(0, QColor(14, 11, 14, 0))
            g.setColorAt(1, QColor(14, 11, 14, 245))
            p.fillRect(fade, g)
        if self.smax > 0:  # barra de scroll fina, solo informa
            th = max(24.0, view * view / height)
            ty = top + TABS_H + (view - th) * (self.scur[t] / self.smax)
            p.setPen(Qt.NoPen)
            p.setBrush(ui.alpha(ui.WHITE, 0.22))
            p.drawRoundedRect(QRectF(rect.right() - 7, ty, 3, th), 1.5, 1.5)
        self._moving = moving

    def _ring(self, p, r, radius, key, dt):
        """Anillo de foco de teclado con fundido de 100 ms."""
        f = self.anims.to(("f", key), 1.0 if self.kb and self.focus == key else 0.0, dt, 0.10, "exp")
        if f > 0.01:
            p.save()
            p.setOpacity(p.opacity() * f)
            ui.focus_ring(p, r, radius, self.look)
            p.restore()

    def _paint(self, p, items, rect, scroll, alpha, dy, live, dt, tab):
        """Pinta una pestaña. live=False (la que sale): estática, sin tocar animaciones. Devuelve si algo sigue moviéndose."""
        look, a, light, moving = self.look, self.anims, self.look.light, False
        hov, prs = ui.dur(ui.HOVER_IN, look), ui.dur(ui.PRESS_T, look)
        p.save()
        p.setOpacity(alpha)
        p.translate(rect.left(), rect.top() + TABS_H - scroll + dy)
        if not items:
            ui.text(p, QRectF(PAD, 24, rect.width() - 2 * PAD, 24), EMPTY if not self.tree_fn() else "Nada por aquí.",
                    13, ui.TEXT_2)
        groups = {}
        for it in items:
            kind, r, lab = it["t"], it["rect"], it["label"]
            if kind == "sec":
                ui.text(p, r, lab, 11, ui.alpha(ui.WHITE, 0.55), 600, tracking=1.0)
                continue
            iid = it["id"]
            h = pr = 0.0
            if live:
                h = a.to(("h", iid), 1.0 if self.hover == iid else 0.0, dt, hov, "exp")
                pr = a.to(("p", iid), 1.0 if self.down == iid else 0.0, dt, prs, "exp")
            if kind in ("chip", "bt"):
                p.setPen(Qt.NoPen)
                p.setBrush(ui.alpha(ui.WHITE, (0.06 if kind == "chip" else 0.07) + 0.06 * h + 0.05 * pr))
                p.drawRoundedRect(r, ui.R_CHIP, ui.R_CHIP)
                if kind == "chip" and it["on"]:
                    groups[it["group"]] = r
                if kind == "bt":
                    ui.text(p, r.adjusted(8, 0, -8, 0), lab, 13, ui.TEXT, 500, Qt.AlignCenter)
            else:
                ui.hover_bg(p, r, ui.R_CARD, h, pr)
                inner = QRectF(r.x() + 8, r.y(), r.width() - 16, r.height())
                if it.get("icon"):  # icono de 18 px al 60 %, sin caja
                    ui.glyph(p, QRectF(inner.x(), r.y(), 18, r.height()), it["icon"], 18, ui.TEXT_2)
                    inner.setLeft(inner.left() + 30)
                right = 56 if kind == "sw" else 28
                title = QRectF(inner.x(), r.y() + (9 if it["desc"] else 0), inner.width() - right,
                               20 if it["desc"] else r.height())
                danger = it["label"] == DANGER
                ui.text(p, title, it["label"], 14, RED if danger else ui.TEXT, 600)
                if it["desc"]:
                    ui.text(p, QRectF(inner.x(), r.y() + 29, inner.width() - right, 16), it["desc"], 12,
                            ui.alpha(RED, 0.6) if danger else ui.TEXT_2, 400)
                if kind == "sw":
                    goal = 1.0 if it["on"] else 0.0
                    if not live:
                        on = goal
                    elif light:
                        on = a.to(("on", iid), goal, dt, 0.10)
                    else:
                        on = a.spring(("on", iid), goal, dt)
                    ui.switch(p, QRectF(r.right() - 8 - 40, r.center().y() - 11, 40, 22), on, h, look)
                else:
                    ui.glyph(p, QRectF(r.right() - 36, r.y(), 28, r.height()), "chevron", 12,
                             ui.alpha(RED, 0.5) if danger else ui.alpha(ui.WHITE, 0.40))
            if live and kind != "chip":  # el anillo de los chips va tras el indicador
                self._ring(p, r, ui.R_CHIP if kind == "bt" else ui.R_CARD, iid, dt)

        # indicador de cada grupo de chips: 220 ms suave desde donde está; si cambia de fila, fundido cruzado
        for g, tgt in groups.items():
            goal = [tgt.x(), tgt.y(), tgt.width(), tgt.height()]
            st = self.ind.get((tab, g)) if live else None
            if not live or st is None or light:
                st = {"cur": list(goal), "old": None, "f": 1.0}
            elif abs(st["cur"][1] - goal[1]) > 4:
                st.update(old=st["cur"], cur=list(goal), f=0.0)
            elif live:
                st["cur"] = [ui.smooth(v, gv, dt, 0.22) for v, gv in zip(st["cur"], goal)]
            if live:
                self.ind[(tab, g)] = st
                st["f"] = ui.approach(st["f"], 1.0, dt, 0.11)
                moving |= st["f"] < 1.0 or max(abs(v - gv) for v, gv in zip(st["cur"], goal)) > 0.3
            for rr, k in ((st["old"], 1 - st["f"]), (st["cur"], st["f"] if st["old"] else 1.0)):
                if rr and k > 0.01:
                    p.setOpacity(alpha * k)
                    p.setBrush(ui.alpha(look.accent, 0.18))
                    p.setPen(QPen(ui.alpha(look.accent, 0.85), 1))
                    p.drawRoundedRect(QRectF(*rr).adjusted(0.5, 0.5, -0.5, -0.5), ui.R_CHIP, ui.R_CHIP)
            p.setOpacity(alpha)
        for it in items:
            if it["t"] == "chip":
                col = ui.TEXT if it["on"] else ui.alpha(ui.WHITE, 0.72)
                ui.text(p, it["rect"].adjusted(8, 0, -8, 0), it["label"], 13, col, 500, Qt.AlignCenter)
                if live:
                    self._ring(p, it["rect"], ui.R_CHIP, it["id"], dt)
        p.restore()
        return moving
