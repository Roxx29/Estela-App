# Capa de acabado y estilo Neón — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Una capa de acabado común (resplandor, viñeta, grano, paralaje, golpe) para los cuatro estilos de letra y un estilo nuevo, Neón.

**Architecture:** La lógica pura de Neón va en `brillomusical/neon.py` (sin Qt, con tests), como `kinetic.py`. Lo que pinta la capa común (grano, viñeta, resplandor y su caché) va en `brillomusical/finish.py`. `constellation.py` solo gana el pintor `_neon`, la llamada a la capa en `paintEvent` y el resplandor en cada estilo.

**Tech Stack:** Python, PySide6 (QPainter ráster), unittest.

**Spec:** `docs/superpowers/specs/2026-11-15-acabado-y-neon-design.md`

## Global Constraints

- Tests: `python -m unittest discover -s tests` (todos en verde al final de cada tarea).
- Nunca ejecutar el build del .exe. No se toca `Estela.spec`, `build.bat` ni el workflow.
- Calidad Ligera (`self.quality.light`): sin grano, paralaje, reflejo ni resplandor desenfocado.
- Nada de desenfoque por fotograma: todo desenfoque se hornea en caché.
- Lo que dependa de la canción sale de `pos` (posición), no de `now`: pausa y saltos dan el mismo dibujo. La deriva del paralaje sale de `now` y se congela si `not self.animating`.
- Seguridad visual: un tartamudeo completo cada 0,35 s como mucho; la palabra que suena nunca baja de 0,3.
- Sin dependencias ni archivos de fuente nuevos (Bahnschrift, `kind="heavy"` de `_font`).
- Comentarios y textos en español, estilo del repo (líneas ≤ 120).
- Presupuesto offscreen 1280×720: cada estilo < 4 ms por fotograma en Alta (como `test_presupuesto_por_fotograma`).

## Review Focus

1. Portada gris, negra o blanca → el tubo de Neón sigue vivo (saturación ≥ 0,7, luminosidad ≥ 0,55). Test en Task 1.
2. Rap rápido (palabras de 0,1 s seguidas) → no más de un tartamudeo cada 0,35 s. Test en Task 1.
3. Línea vacía (`words: []`), una sola palabra, duración 0 → sin excepción. Tests en Task 1 y Task 4.
4. Cambio de tamaño de ventana, pantalla > 4 MP y franja derecha reservada → viñeta rehecha, grano apagado, letra dentro del ancho libre. Test en Task 2 y Task 4.
5. Loco: la instantánea del estilo que se va no lleva la capa pintada dos veces. Test en Task 2.

---

### Task 1: `neon.py`, lógica pura

**Files:**
- Create: `brillomusical/neon.py`
- Test: `tests/test_neon.py`

**Interfaces (Produces):**
- `OFF, SUNG, FLOOR, STUTTER, GAP = 0.22, 0.55, 0.3, 0.2, 0.35`; `HORIZON = 0.62`; `SIZE = 0.13`
- `tube(rgb) -> (r, g, b)`: el color en HLS con saturación ≥ 0,7 y luminosidad en 0,55..0,7.
- `accent(rgb) -> (r, g, b)`: `tube` con el matiz +30°.
- `stutters(starts) -> list[bool]`: True en la primera palabra y en cada palabra que empieza ≥ `GAP` después de la última True.
- `brightness(tw, dur, seed, stutter=True) -> float`: brillo del tubo. `tw < 0` → `OFF`. Con `stutter`, en 0..`STUTTER` s: destello a 1,0 (0–0,04), caída (0,04–0,09), 0,8 (0,09–0,13), caída (0,13–0,20; ±30 % de duración según `seed`), y de ahí a 1,0; las caídas nunca bajan de `FLOOR`. Sin `stutter` o con `dur < 0.25`: sube de `OFF` a 1,0 en 0,06 s. Mientras suena: 1,0 ±4 % a 9 Hz. Tras `dur`: baja a `SUNG` en 0,4 s.
- `drop(dt) -> float`: multiplicador tras un drop: `FLOOR` en 0..0,08 s, de 1,3 a 1,0 con out_cubic en 0,08..0,43 s, 1,0 fuera.
- `prev_line(age) -> float`: brillo de la línea anterior: de `SUNG` a `OFF` en 0,6 s con un parpadeo a 0,4 en 0,10..0,16 s.
- `ripple(y, pos, beat) -> float`: desplazamiento horizontal en px de la franja `y` del reflejo: `(3 + 4 * beat) * sin(2π (0.6 * pos + y / 38))`.

- [ ] **Step 1: Tests que fallan** (`tests/test_neon.py`, unittest):

```python
def test_tubo_vivo_con_portada_gris(self):
    for rgb in ((128, 128, 128), (10, 10, 10), (250, 250, 250), (230, 60, 60)):
        h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in neon.tube(rgb)))
        self.assertGreaterEqual(s, 0.69); self.assertGreaterEqual(l, 0.54)
    self.assertNotEqual(neon.accent((230, 60, 60)), neon.tube((230, 60, 60)))

def test_brillo(self):
    self.assertEqual(neon.brightness(-1, 0.5, 7), neon.OFF)
    for seed in range(20):
        for i in range(0, 60):
            b = neon.brightness(i / 100, 0.6, seed)
            self.assertGreaterEqual(b, neon.FLOOR); self.assertLessEqual(b, 1.05)
        self.assertEqual(neon.brightness(0.1, 0.6, seed), neon.brightness(0.1, 0.6, seed))  # determinista
    self.assertAlmostEqual(neon.brightness(5.0, 0.6, 7), neon.SUNG)
    self.assertGreater(neon.brightness(0.02, 0.6, 7), 0.9)   # primer destello
    self.assertLess(neon.brightness(0.07, 0.6, 7), 0.6)      # caída
    for dur in (0.0, 0.1):                                    # palabra muy corta o de duración 0: sin fallo
        self.assertGreaterEqual(neon.brightness(0.05, dur, 7), neon.FLOOR)

def test_un_tartamudeo_cada_035(self):
    starts = [i * 0.1 for i in range(20)]                     # rap rápido
    on = [t for t, s in zip(starts, neon.stutters(starts)) if s]
    self.assertTrue(all(b - a >= neon.GAP - 1e-9 for a, b in zip(on, on[1:])))
    self.assertEqual(neon.stutters([]), []); self.assertEqual(neon.stutters([3.0]), [True])

def test_drop_linea_anterior_y_ondas(self):
    self.assertEqual(neon.drop(-1), 1.0); self.assertEqual(neon.drop(0.04), neon.FLOOR)
    self.assertGreater(neon.drop(0.09), 1.2); self.assertEqual(neon.drop(2), 1.0)
    self.assertAlmostEqual(neon.prev_line(0), neon.SUNG); self.assertAlmostEqual(neon.prev_line(3), neon.OFF)
    self.assertLessEqual(abs(neon.ripple(10, 1.0, 0.0)), 3); self.assertLessEqual(abs(neon.ripple(10, 1.0, 1.0)), 7)
```

- [ ] **Step 2:** `python -m unittest tests.test_neon` → falla (no existe el módulo).
- [ ] **Step 3:** Implementar `neon.py` (solo `math`, `colorsys`; docstring de módulo como los demás estilos).
- [ ] **Step 4:** `python -m unittest tests.test_neon` → OK.
- [ ] **Step 5:** Commit `Neón: lógica pura del encendido, color del tubo y ondas del reflejo`.

### Task 2: `finish.py`, capa común (grano, viñeta, resplandor) y enganche

**Files:**
- Create: `brillomusical/finish.py`
- Modify: `brillomusical/constellation.py` (`__init__` ~102, `paintEvent` 718-721, `_nyc_bg` 1473-1493, `resizeEvent`)
- Test: `tests/test_finish.py`

**Interfaces (Produces):**
- `class Finish` con `__init__(self)`, y:
  - `draw(self, p, w, h, now, beat, light, paper=False, grain=True)`: nada si `light`. Grano (mosaico 128 px, alfa 8, cambia a 12 fps; mitad de opacidad si `paper`; apagado si `w * h * dpr² > 4_000_000` o `grain=False`) y viñeta en caché (radial, 0 hasta 0,55 del radio y 0,45 de alfa en la esquina; 0,25 si `paper`; opacidad × (1 + 0,06 × beat)). La viñeta se rehace si cambia tamaño o `paper`.
  - `bloom(self, pm, rgb) -> QPixmap`: resplandor de un pixmap de texto: silueta teñida de `rgb` (SourceIn), con margen de 0,35 × alto, reducida a 1/4 con suavizado. Caché propia `OrderedDict` por `(pm.cacheKey(), rgb)`, 120 entradas.
  - `draw_bloom(self, p, pm, target, rgb, strength)`: pinta `bloom(pm, rgb)` centrado en `target` (QRectF del texto), ampliado al tamaño con margen, `CompositionMode_Plus`, opacidad `min(1, strength)`; restaura modo y opacidad.
  - `drift(now) -> (dx, dy)` (función de módulo): `(6 * sin(2π · 0.05 · now), 6 * sin(2π · 0.037 · now + 1.3))`.
- En `LyricsWindow`: `self.finish = finish.Finish()`; `self.grain`/`self.vignette` desaparecen.

- [ ] **Step 1: Tests que fallan** (`tests/test_finish.py`, Qt offscreen como `test_constellation.py`):
  - `test_ligera_no_pinta`: `QImage` 320×180 rellena de gris (128); `draw(..., light=True)` la deja idéntica; con `light=False` la esquina (2, 2) es más oscura que el centro.
  - `test_vignette_se_rehace_al_cambiar_de_tamaño`: dos `draw` con tamaños distintos no fallan y la segunda viñeta mide lo nuevo.
  - `test_grano_apagado_en_4k`: con `w, h = 3840, 2160` el centro queda igual que sin grano (comparar con `grain=False`).
  - `test_bloom_en_cache_y_mas_grande`: `bloom(pm, rgb)` devuelve el mismo objeto la segunda vez; `draw_bloom` sobre fondo negro deja píxeles no negros fuera del rectángulo del texto.
  - `test_deriva_acotada`: `abs(dx) <= 6 and abs(dy) <= 6` para 100 instantes.
  - En `tests/test_constellation.py`, `test_loco_sin_capa_doble`: con `style_setting="loco"`, contar llamadas a `win.finish.draw` (envoltorio) durante un `render` con transición de Loco en marcha: exactamente 1.
- [ ] **Step 2:** correr → fallan.
- [ ] **Step 3:** Implementar `finish.py`. En `paintEvent`, tras `_loco_draw` y antes del aviso: `self.finish.draw(p, w, h, now, effects.env(now - self.beat_t, 0.04, 0.22), self.quality.light, paper=self.style == "ribbon")`. Quitar de `_nyc_bg` el bloque de grano y viñeta (1473-1493).
- [ ] **Step 4:** `python -m unittest discover -s tests` → OK.
- [ ] **Step 5:** Commit `Capa de acabado: grano, viñeta y resplandor comunes a todos los estilos`.

### Task 3: el acabado en cada estilo actual

**Files:**
- Modify: `brillomusical/constellation.py` (`_paint` 762, `_label`, `_kinetic` 1798-1823, `_nyc` palabra actual, `_ribbon` fondo), `brillomusical/kinetic.py` (`PENDING_ALPHA`)
- Test: `tests/test_constellation.py`, `tests/test_kinetic.py`

**Interfaces (Consumes):** `Finish.draw_bloom`, `finish.drift` (Task 2).

- [ ] **Step 1: Test que falla** en `tests/test_constellation.py`: `test_todos_los_estilos_en_alta_y_ligera`: para cada estilo de `kinetic.STYLES` y `Governor("high")` / `Governor("light")`, `win._apply_style(style)` y pintar en `(0.1, 0.5, 1.2, 2.5, 3.5, 8.0, 14.2)` sin excepción; en Alta, medir como `test_presupuesto_por_fotograma` y exigir < 4 ms; comprobar que en Alta `win.finish.draw_bloom` se llama al menos una vez en constellation, kinetic y nyc, y ninguna en ribbon ni en Ligera.
- [ ] **Step 2:** correr → falla.
- [ ] **Step 3:** Implementar:
  - Constelación: en `_label`, si `live` y la palabra es la actual, `draw_bloom(p, pm, rect, color_de_la_voz, 0.35 + 0.25 * beat)`. Paralaje: `p.translate(*finish.drift(now))` solo alrededor de `self.backdrop.draw` y `_background` (si `self.animating` y no Ligera), con `save/restore`.
  - Latido: `draw_bloom` en la palabra que suena (color `self.rgb` aclarado hacia blanco 0,5); `kinetic.PENDING_ALPHA = 0.35`; línea anterior a 0,25.
  - Nueva York: `draw_bloom` en la palabra que suena con `self.rgb`.
  - Cinta: sin resplandor; sombra suave bajo la cinta (el trazo de la cinta desplazado 0,012 × alto hacia abajo, negro alfa 28, antes de pintarla).
  - Escala con el golpe ≤ 1,03 donde hoy no haya ya una mayor.
- [ ] **Step 4:** `python -m unittest discover -s tests` → OK (ajustar `test_kinetic.py` si fija 0,45).
- [ ] **Step 5:** Commit `Acabado en Constelación, Latido, Cinta y Nueva York`.

### Task 4: estilo Neón (pintor y registro)

**Files:**
- Modify: `brillomusical/kinetic.py:8-9,20-25`, `brillomusical/constellation.py` (`_paint` 750-753, `_apply_style`, nuevo `_neon`), `brillomusical/panels.py:230`
- Test: `tests/test_kinetic.py:36-45`, `tests/test_loco.py:19`, `tests/test_constellation.py`

**Interfaces (Consumes):** todo `neon.py` (Task 1); `Finish.bloom`, `Finish.draw_bloom` (Task 2).

- [ ] **Step 1: Tests que fallan:**
  - `test_kinetic.py`: ciclo `nyc → neon → loco`; géneros `("Dance", "neon")`, `("Electronic", "neon")`, `("House", "neon")`, `("Disco", "neon")`, `("Synth-Pop", "neon")`; se quedan `("Pop Latino", "kinetic")`, `("K-Pop", "kinetic")`, `("Rock", "kinetic")`.
  - `test_loco.py`: la tupla de estilos incluye `"neon"`.
  - `test_constellation.py`: el test de Task 3 ya recorre `kinetic.STYLES`; añadir para `neon`: `self.win.set_lyrics("", [])` (sin letra), anuncio (`snap` con `ad=True`), `reserve_right(320)` y una letra por líneas sin tiempos por palabra, todo sin excepción; con franja reservada, ninguna palabra pasa de `1280 - 320` (exponer los rectángulos de la última línea en `self.neon_rects`).
- [ ] **Step 2:** correr → fallan.
- [ ] **Step 3:** Implementar:
  - `kinetic.py`: `"neon"` al final de `STYLES`, `STYLE_NAMES["neon"] = "Neón"`; en `GENRES`, fila nueva `("neon", ("electronic", "dance", "house", "edm", "synth", "disco", "techno", "trance"))` **antes** de la de `kinetic` (que pierde esas palabras; «synth-pop» debe dar neon y «pop» kinetic).
  - `_paint`: `if self.style == "neon": return self._neon(p, now, w, h)`.
  - `_neon(p, now, w, h)`: fondo `color.mix(self.rgb, (0, 0, 0), 0.94)`; sin canción / anuncio / sin letra / instrumental: mismos mensajes y carátula grande que Latido (reutilizar `self.cover.set_hero`, `draw_hero`, `_message`, `_countdown`). Línea actual como en `_kinetic` (mismo `kinetic.wrap`, ≤ 2 filas, `neon.SIZE * h`, mayúsculas, `kind="heavy"`), centrada en el ancho libre (`w - self.reserved`), base de la última fila en `neon.HORIZON * h - 0.04 * h`. Por palabra: `b = neon.brightness(tw, dur, crc32, stutter) * neon.drop(pos_desde_el_drop)`; tubo apagado = pixmap del color `neon.tube(...)` a opacidad `neon.OFF`; encendido = pixmap blanco (mezcla 15 % del color) a opacidad `b`, halo corto `draw_bloom(…, 0.8 * b_halo)` y, en Alta, halo largo (el mismo bloom ampliado ×1,8 a `0.3 * b_halo`), con `b_halo` = brillo 0,03 s antes y +25 % / +8 % de tamaño con el golpe. Color: `neon.tube(self._voice(voz))`; en estribillo (`self.chorus`), `neon.accent`. Línea anterior encima a 0,45 × tamaño con `neon.prev_line(edad)`. Línea de horizonte: 1 px del color al 0,25. Reflejo (solo Alta): los blooms de la línea, volteados bajo el horizonte, estirados ×1,15, opacidad 0,28, en franjas de 4 px desplazadas `neon.ripple(y, pos, beat)`, con un degradado a negro en caché encima; horneado en un pixmap por línea (clave: línea, tamaño, color, dpr) y redibujado por franjas.
  - `_apply_style`: vaciar las cachés de Neón al salir.
  - `panels.py:230`: `"neon": self._speaker`.
- [ ] **Step 4:** `python -m unittest discover -s tests` → OK, presupuesto < 4 ms en Neón.
- [ ] **Step 5:** Commit `Estilo Neón: letreros que se encienden al cantarse, con reflejo`.

### Task 5: documentación y verificación

**Files:** `README.md:17-22,55`, `docs/decisiones.md`, `brillomusical/constellation.py` (`HELP` si cambia)

- [ ] **Step 1:** README: «Cinco estilos de letra»; línea «**Neón**: las palabras se encienden como letreros al cantarse, con el color de la portada y reflejadas en un suelo mojado.»; Automático: «electrónica y dance, con Neón; pop, latino, reggaetón y rock, con Latido»; Loco menciona Neón; Calidad: «Ligera quita resplandor, grano y reflejos.»
- [ ] **Step 2:** `docs/decisiones.md`: fecha, petición, plan elegido (C + Neón) y motivo.
- [ ] **Step 3:** `python -m unittest discover -s tests` completo; abrir la app (`python run.py`) y capturar cada estilo para revisión visual.
- [ ] **Step 4:** Revisión (`ponytail-review` + revisor de código) y commit.
