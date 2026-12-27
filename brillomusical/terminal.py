"""Terminal: la letra se teclea en la consola de fósforo de un monitor CRT antiguo (lógica pura, sin Qt).

Todo sale de la posición de la canción (tiempo desde cada palabra, desde cada letra); golpe y drop salen de su
instante (`now`) y se apagan solos. El cambio de línea usa el cruce común de `arc` (pair/crossfade): la línea
vieja sube una fila y encoge a tamaño de historial mientras la nueva entra por abajo, como una consola real.
Momento firma del drop: pérdida de sincronía vertical (la imagen cae, salta y rebota), la línea se convierte en
caracteres aleatorios y se descifra de izquierda a derecha mientras el log escupe líneas.
"""
import colorsys
import math

from . import arc, color, effects

BG = (6, 10, 11)  # cristal apagado: oscuro frío (con fósforo verde o ámbar nunca sale oliva)
P1, AMBER = (0x33, 0xFF, 0x99), (0xFF, 0xB0, 0x00)  # reservas: fósforo P1 y ámbar (carátula gris cálida o clara)
SIZE, HSIZE = 0.078, 0.042  # letra de la línea actual y del historial (·alto): 56 px (mayúscula ≈ 39 px) y 30 px a 720
X, Y = 0.065, 0.60  # margen izquierdo (·ancho) y centro de la 1.ª fila de la línea actual (·alto)
LOG_W = 0.22  # ancho de la zona del log a la derecha (·ancho disponible)
HIST = (0.12, 0.08, 0.05)  # opacidad del historial: la línea anterior y las dos de antes (no compite)
STEP, JITTER, LETTERS_MAX = 0.025, 0.30, 0.18  # tecleo: 25 ms por letra ±30 %, como mucho 0,18 s por palabra
AHEAD = 0.06  # el cursor va 60 ms por delante de la siguiente letra (anticipación)
ANTICIP = 0.12  # s antes de una palabra en que su sugerencia empieza a encenderse
COOL = 0.25  # s que tarda la palabra cantada en pasar del blanco caliente al color del fósforo
BEAT_LUM = 0.12  # golpe: la luminancia de la línea actual sube un 12 % (parpadeo de tensión)
ENTRY = 0.12  # s de escalonado de las sugerencias al entrar la línea (más los 0,18 del cruce: ≤ 0,30)
PROMPT, PROMPT_V2 = "> ", "» "  # voz principal y segunda voz (dúo)
CHARSET = "#$%&@*+=?/\\|<>[]{}~^01ABCDEFXZ§Ø¥£"  # caracteres del descifrado (todos existen en Cascadia/Consolas)
LOG_SPEED = 1.6  # líneas de log por segundo en la estrofa (×energía, ×estribillo)
POWER = 1.5  # s finales de la canción: el CRT se apaga hasta quedar en un punto


def _hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


def _rgb(h, l, s):
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb(h, l, s))


def phosphor(rgb):
    """Color del fósforo: el matiz de la carátula a L 0,62 y S ≥ 0,70; gris o extremo: P1 (frío) o ámbar (cálido)."""
    h, l, s = _hls(rgb)
    if s < 0.18 or not 0.04 < l < 0.97:
        return AMBER if rgb[0] - rgb[2] > 6 else P1
    return color.legible(_rgb(h, 0.62, max(0.70, min(s, 0.88))), BG, 4.5)


def hot(rgb):
    """Blanco caliente de la palabra que suena: el fósforo casi saturado a blanco."""
    return color.mix(rgb, (255, 255, 255), 0.78)


def lit(rgb):
    """Fósforo encendido de la línea actual: el matiz del fósforo a luminosidad 0,90 (se lee a la primera)."""
    h, _, s = _hls(rgb)
    return _rgb(h, 0.90, max(0.70, s))


def ghost(rgb):
    """Sugerencia (palabras aún no tecleadas, como el autocompletado de fish): fósforo apagado, contraste ≥ 3:1."""
    return color.legible(color.mix(BG, rgb, 0.42), BG, 3.0)


def wrap(text, cols, indent=2):
    """Filas de como mucho `cols` caracteres (las de continuación, sangradas `indent`): [(inicio, fin)].

    Si caben en dos filas, el corte va en el espacio más cercano al 55 % y la 2.ª fila lleva al menos 2 palabras
    si se puede (nunca una palabra huérfana). Más largas: reparto voraz. Sin espacio: corte duro.
    """
    cols = max(4, cols)
    n = len(text)
    if n <= cols:
        return [(0, n)]
    room2 = cols - indent
    cands = [i for i, c in enumerate(text) if c == " " and i + 1 <= cols and n - i - 1 <= room2 and i > 0]
    if cands:
        def score(i):
            orphan = " " not in text[i + 1:].strip()
            return (orphan, abs(i + 1 - 0.55 * n))
        cut = min(cands, key=score) + 1
        return [(0, cut), (cut, n)]
    rows, i = [], 0
    while i < n:
        room = cols - (indent if rows else 0)
        if n - i <= room:
            rows.append((i, n))
            break
        cut = text.rfind(" ", i, i + room + 1)
        end = cut + 1 if cut > i else i + room
        rows.append((i, end))
        i = end
    return rows


def _rand(seed, k):
    """0..1 determinista por (semilla, índice)."""
    return (((seed * 31 + k) * 2654435761) >> 8 & 1023) / 1023


def char_times(times, ends, words, seed, prefix=2):
    """Instante en que se teclea cada carácter de prefijo + " ".join(words).

    El prefijo ya está escrito. Cada palabra se teclea desde su inicio a 25 ms por letra con un ±30 % irregular,
    como mucho min(0,18 s, la mitad de lo que dura). El espacio cae con la última letra. Siempre creciente.
    """
    out, last, k = [-1e9] * prefix, -1e9, 0
    for i, word in enumerate(words):
        t0 = times[i] if i < len(times) else max(last, 0.0)
        dur = (ends[i] if i < len(ends) else t0 + 0.4) - t0
        n = len(word)
        total = min(STEP * (n - 1), LETTERS_MAX, 0.5 * dur if dur > 0 else LETTERS_MAX)
        steps = [1 - JITTER + 2 * JITTER * _rand(seed, k + j) for j in range(n)]
        acc, norm = 0.0, sum(steps[:-1]) or 1.0
        for j in range(n):
            last = max(last, t0 + total * acc / norm)
            out.append(last)
            acc += steps[j]
        if i + 1 < len(words):
            out.append(last)
        k += n + 1
    return out


def spans(words, prefix=2):
    """(inicio, fin) en caracteres de cada palabra dentro de prefijo + " ".join(words)."""
    out, x = [], prefix
    for wd in words:
        out.append((x, x + len(wd)))
        x += len(wd) + 1
    return out


def cursor_on(pos, last, nxt):
    """¿Se ve el cursor? Fijo mientras teclea; si espera, parpadea a 1 Hz (por posición: en pausa no cambia)."""
    if nxt is not None and nxt - pos < 0.3:
        return True
    return (pos - last) % 1.0 < 0.55


def anticip(tw):
    """Anticipación de una palabra que va a sonar dentro de -tw s: 0 en reposo → 1 justo al empezar."""
    if tw >= 0 or tw < -ANTICIP:
        return 0.0
    return effects.smooth((tw + ANTICIP) / ANTICIP)


def cool(age):
    """Blanco caliente que le queda a una palabra que terminó hace `age` s."""
    return 1.0 - effects.smooth(age / COOL) if age >= 0 else 1.0


def cross(times, ends, pos):
    """(vieja, nueva, alfa_vieja, alfa_nueva, k) con el cruce común de arc; k = avance del scroll 0..1."""
    old, new = arc.pair(times, ends, pos)
    if old < 0 or new < 0:
        return old, new, 0.0, (1.0 if new >= 0 else 0.0), 1.0
    a_old, a_new = arc.crossfade(pos, ends[old], times[new])
    return old, new, a_old, a_new, 1.0 - math.sqrt(a_old)


def entry(j, n, pos, old_end, new_start):
    """Alfa de la sugerencia de la palabra j de n al entrar la línea: el cruce retrasado con un escalonado en ola."""
    return arc.crossfade(pos - effects.stagger(j, n, ENTRY), old_end, new_start)[1]


def old_alpha(a_old):
    """La línea vieja no desaparece: queda en el historial al 12 % (nunca compite con la nueva)."""
    return max(HIST[0], a_old)


def hist_alpha(slot, s):
    """Opacidad de la línea `slot` del historial (1 = la de antes de la anterior) mientras el scroll va por s."""
    a = HIST[slot - 1] if slot - 1 < len(HIST) else 0.0
    b = HIST[slot] if slot < len(HIST) else 0.0
    return a + (b - a) * s


def last_alpha(pos, end):
    """Última línea de la canción: se queda y se funde en 1,8 s (§9)."""
    return 1.0 - effects.smooth((pos - end - 1.0) / 1.8)


# --- drop: pérdida de sincronía y descifrado (dt = now − drop_t) ---
SYNC = 1.6  # s que dura el momento firma


def sync_y(dt):
    """Desplazamiento vertical de la imagen (px a 720 de alto): cae 14 px, salta −30 y vuelve con rebote."""
    if dt < 0 or dt >= SYNC:
        return 0.0
    if dt < 0.12:
        return 14 * effects.in_out(dt / 0.12)
    return -30 * (1 - effects.spring(dt - 0.12, 0.30, 0.45))


def gather(dt):
    """Recogida 0..1 (0-0,12 s): la escena pierde un 15 % de luz antes del impacto."""
    return effects.bump(dt / 0.24) if 0 <= dt < 0.12 else 0.0


def tear(dt):
    """Desgarro horizontal 0..1 durante el impacto (0,12-0,40 s)."""
    return (1 - (dt - 0.12) / 0.28) ** 2 if 0.12 <= dt < 0.40 else 0.0


def snow(dt):
    """Opacidad de las franjas de nieve del impacto (0,12-0,45 s)."""
    return 0.55 * (1 - (dt - 0.12) / 0.33) if 0.12 <= dt < 0.45 else 0.0


def roll(dt):
    """Barra de borrado vertical que sube por la pantalla (0..1 desde abajo) o None."""
    return 1.15 - 1.3 * (dt - 0.12) / 0.45 if 0.12 <= dt < 0.57 else None


def flash(dt):
    """Fogonazo del impacto: 0,14 durante 2 fotogramas (≤ 0,18, fotosensibilidad)."""
    return 0.14 if 0.12 <= dt < 0.155 else 0.0


def decrypted(dt, n):
    """Cuántos caracteres de la línea (de izquierda a derecha) ya están descifrados; n = sin descifrado."""
    if dt < 0.12 or dt >= SYNC:
        return n
    if dt < 0.40:
        return 0
    per = min(0.03, 0.9 / max(1, n))  # 30 ms por carácter; una línea larga se descifra en ≤ 0,9 s
    return min(n, int((dt - 0.40) / per))


def glyph(k, dt, salt=0):
    """Carácter aleatorio (determinista) del puesto k: cambia cada 50 ms."""
    return CHARSET[int(effects.jit(k * 7 + int(dt / 0.05) * 13, salt) * len(CHARSET)) % len(CHARSET)]


def log_rate(lift, energy, chorus, outro, gap, dt):
    """Velocidad del log (líneas/s): más con energía y estribillo, ×0,3 al final, ×0,6 en el instrumental;
    en la cola del drop escupe 8 líneas de golpe (0,40-0,90 s)."""
    v = LOG_SPEED * (0.6 + 0.8 * energy + 0.6 * chorus) * (1 - 0.7 * outro) * (0.6 if gap else 1.0)
    return v + (16.0 if 0.40 <= dt < 0.90 else 0.0)


def band(pos):
    """Altura (·alto) de la franja de refresco: baja una vez cada 4 s."""
    return (pos / 4.0) % 1.0 * 1.3 - 0.15


def power(pos, duration):
    """Apagado del CRT en los últimos 1,5 s: (escala x, escala y, brillo del punto) o None si no toca."""
    if not duration:
        return None
    u = pos - (duration - POWER)
    if u < 0:
        return None
    if u < 0.45:
        return 1.0, 1 - 0.995 * effects.smooth(u / 0.45) ** 2, 0.0
    if u < 0.75:
        return 1 - 0.996 * effects.smooth((u - 0.45) / 0.30), 0.005, 0.0
    return 0.004, 0.005, max(0.0, 1 - (u - 0.75) / 0.75)


def log_lines(seed, n=48):
    """Líneas de sistema deterministas para la columna del log (texto de ambiente, al 12-20 %)."""
    tpl = ("snd: buffer 0x{h:04X} ok", "sync: beat lock {b} bpm", "crt: h-sync {k:.2f} kHz", "lyr: line {i:03d} ready",
           "dsp: fft {f} bins", "fx: phosphor {p}%", "net: stream ok {p}ms", "mem: 0x{h:04X}..0x{g:04X}",
           "gpu: frame {i:05d}", "tty1: echo on")
    out, t = [], 3.0
    for i in range(n):
        r = _rand(seed, i)
        t += 0.05 + 1.7 * _rand(seed, i + 97)
        msg = tpl[int(r * len(tpl)) % len(tpl)].format(h=int(_rand(seed, i + 7) * 65535),
                                                         g=int(_rand(seed, i + 11) * 65535), b=90 + int(r * 60),
                                                         k=15.6 + r, i=i * 7 + 3, f=512 << (i % 3), p=int(r * 99))
        out.append(f"[{t:8.3f}] {msg}")
    return out


def hex_lines(seed, n=48):
    """Volcado hexadecimal para la 2.ª columna del estribillo."""
    return [f"{i * 16:04X} " + " ".join(f"{int(_rand(seed, i * 8 + j) * 255):02X}" for j in range(4)) for i in range(n)]
