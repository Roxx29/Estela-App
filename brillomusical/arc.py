"""Arco de la canción: en qué parte va y con cuánta fuerza, para que la escena de cada estilo evolucione (sin Qt).

Una sola fuente para todos los estilos: read(win, st, now, pos) da las señales del fotograma y camera() la
deriva de cámara. Todo lo que se mueve sale de la posición de la canción (en pausa la escena queda quieta);
golpe y drop salen de su instante y se apagan solos.
"""
import bisect
import math
from collections import namedtuple

from . import effects, layout, sinletra

MOOD = {"calm": 0.15, "normal": 0.5, "intense": 0.85}  # ambiente → fuerza de la escena
RAMP = 2.0  # s: el ambiente cambia de escena sin saltos
CHORUS_IN, CHORUS_OUT = 0.6, 1.2  # s (por posición): entrar y salir del estribillo
OUTRO_IN, OUTRO_TAIL = 2.0, 0.9  # el final sube en la última estrofa o pasado el 90 % de la canción

# mood/chorus/drop/beat/energy/outro/lift: 0..1. part: "verse", "chorus" u "outro". stanza: índice (−1 sin letra).
Arc = namedtuple("Arc", "mood chorus drop beat energy outro lift part stanza progress")


def _clamp(v):
    return max(0.0, min(1.0, v))


def _smooth(t):
    t = _clamp(t)
    return t * t * (3 - 2 * t)


def ramp(st, key, target, now, secs=RAMP):
    """Valor que va hacia `target` sin saltos: al cambiar, rampa de `secs` desde donde estaba (estado en st)."""
    m = st.get(key)
    if m is None:
        m = st[key] = (target, target, now, secs)
    elif m[1] != target:
        m = st[key] = (_at(m, now), target, now, secs)
    return _at(m, now)


def _at(m, now):
    a, b, t0, secs = m
    return a + (b - a) * _smooth((now - t0) / secs)


def mood_level(st, mood, now):
    """Fuerza del ambiente suavizada (rampa de RAMP s al cambiar)."""
    return ramp(st, "arc_mood", MOOD.get(mood, MOOD["normal"]), now)


def chorus_level(stanza, prev_in, cur_in, since):
    """Estribillo 0..1 por posición: sube al entrar en una estrofa repetida y baja al salir de ella."""
    if stanza is None:
        return 0.0
    if cur_in:
        return _smooth(since / CHORUS_IN) if not prev_in else 1.0
    return 1.0 - _smooth(since / CHORUS_OUT) if prev_in else 0.0


def outro_level(stanza, n_stanzas, since, pos, duration):
    """Final 0..1: la última estrofa (si hay más de una) o pasado el 90 % de la duración."""
    a = _smooth(since / OUTRO_IN) if stanza is not None and n_stanzas > 1 and stanza == n_stanzas - 1 else 0.0
    b = _smooth((pos / duration - OUTRO_TAIL) / 0.05) if duration else 0.0
    return max(a, b)


def lift_of(mood, chorus, drop, energy, outro=0.0):
    """Fuerza total de la escena: tranquila ~0,15, estrofa normal ~0,4, estribillo ~0,75, drop ~1."""
    return _clamp(0.6 * mood + 0.35 * chorus + 0.35 * drop + 0.15 * energy - 0.15 * outro)


def read(win, st, now, pos):
    """Señales del fotograma para la ventana `win`; `st` es el diccionario de cachés del estilo."""
    idx = win.line_index(pos) if win.lines else -1
    sk = st.get("arc_stanza")
    if sk is None or sk[0] != idx:  # estrofa de la línea: se calcula una vez por línea
        k = layout.stanza_of(win.groups, idx) if idx >= 0 and win.groups else None
        start = win.lines[win.groups[k][0]][0] if k is not None else 0.0
        chorus = getattr(win, "chorus", set())
        sk = st["arc_stanza"] = (idx, k, start, k is not None and k - 1 in chorus, k in chorus)
    _, k, start, prev_in, cur_in = sk
    since = pos - start
    mood = mood_level(st, getattr(win, "mood", "normal"), now)
    chorus = chorus_level(k, prev_in, cur_in, since)
    spans = getattr(win, "solo_spans", None)
    if spans:  # sin letra no hay estribillos: con la música intensa la escena sube igual
        chorus = max(chorus, sinletra.level(spans, pos) * _clamp((mood - 0.5) / 0.35))
    snap = win.snap or {}
    duration = snap.get("duration") or 0.0
    outro = outro_level(k, len(win.groups), since, pos, duration)
    dk = st.get("arc_drop")
    if dk is None or dk[0] != win.drop_t:  # un drop a menos de 4 s del anterior va a la mitad de fuerza
        dk = st["arc_drop"] = (win.drop_t, 0.5 if dk is not None and win.drop_t - dk[0] < 4.0 else 1.0)
    drop = effects.env(now - win.drop_t, 0.08, 1.8) * dk[1]
    beat = effects.env(now - win.beat_t, 0.04, 0.25)
    energy = _clamp(getattr(getattr(win, "backdrop", None), "energy", 0.0) or 0.0)
    part = "outro" if outro > 0.5 else "chorus" if chorus > 0.5 else "verse"
    return Arc(mood, chorus, drop, beat, energy, outro, lift_of(mood, chorus, drop, energy, outro), part,
               -1 if k is None else k, _clamp(pos / duration) if duration else 0.0)


def camera(pos, lift=0.0, beat=0.0, drop=0.0):
    """(dx, dy, zoom) de la cámara: dx y dy en fracción del lado mayor; deriva lenta por posición.

    Cada capa la multiplica por su profundidad (fondo lejano ~0,3, cerca ~1). La letra no se mueve con ella.
    """
    a = 0.006 + 0.012 * lift
    tau = 2 * math.pi
    dx = a * (math.sin(0.071 * tau * pos) + 0.5 * math.sin(0.173 * tau * pos + 1.3)) / 1.5
    dy = 0.6 * a * (math.sin(0.059 * tau * pos + 0.7) + 0.5 * math.sin(0.137 * tau * pos + 2.1)) / 1.5
    return dx, dy, 1.0 + 0.015 * lift + 0.012 * beat + 0.035 * drop


# --- cruce entre líneas común a los estilos (docs/animacion.md §2): solo depende de pos ---
OUT, HURRY, SHOW = 0.18, 0.12, 0.55  # salida, salida acelerada y punto en que la nueva empieza a verse


def cross_start(old_end, new_start):
    """t0: cuándo empieza a irse la vieja. Instrumental (≥ 12 s): a los 1,8 s, antes de que salte in_gap."""
    if new_start - old_end >= 12:
        return old_end + 1.8
    return min(new_start, max(old_end + 0.10, new_start - 0.25))


def crossfade(pos, old_end, new_start):
    """(alfa_vieja, alfa_nueva): nunca las dos > 0,4 ni un hueco; la vieja acaba ≤ 0,12 s tras llegar la nueva."""
    t0 = cross_start(old_end, new_start)
    k = effects.clamp((pos - t0) / OUT)
    if pos > new_start:
        kn = effects.clamp((new_start - t0) / OUT)
        k = max(k, kn + (1 - kn) * effects.clamp((pos - new_start) / HURRY))
    return (1 - k) ** 2, effects.out_quint((k - SHOW) / (1 - SHOW))


def pair(times, ends, pos):
    """(vieja, nueva) por índice de línea (−1 = ninguna): la nueva se pinta desde t0, antes de su inicio."""
    i = bisect.bisect_right(times, pos) - 1
    if 0 <= i and i + 1 < len(times) and pos >= cross_start(ends[i], times[i + 1]):
        return i, i + 1
    return i - 1, i


def seek_fade(st, pos):
    """< 1 justo tras un salto (> 0,5 s en un fotograma): sin línea vieja y la nueva × esto (fundido de 0,12 s)."""
    last, st["seek_last"] = st.get("seek_last"), pos
    if last is not None and abs(pos - last) > 0.5:
        st["seek_t"] = pos
    t = pos - st.get("seek_t", -1e9)
    return 1.0 if t < 0 or t >= 0.12 else t / 0.12
