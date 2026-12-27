# Guía de animación de los estilos de letra (nivel premium)

Para los 33 estilos ocultos (`kinetic.STYLES` menos `constellation`, `kinetic`, `ribbon`). Dueño: agente Animaciones.
Base: skills `animate`, `choreograph`, `animation-performance`, `emil-design-eng`, `apple-design`, `improve-animations`,
`impeccable`, `hyperframes-animation` (pasadas a QPainter a 50-60 fps) e informe de Investigación (§8).
Ejemplos vivos: `cubes_view.py` y `tunnel_view.py`.

## 0. Reglas de oro

1. **Todo sale de la posición de la canción** (`pos = win.position()`): estado = f(pos − inicio). Nada de estado que
   avance por fotograma salvo fases acumuladas con `tunnel.advance` (solo si `0 < dpos < 0.25`). Pausa = escena quieta;
   salto = se recalcula, sin tirones. Golpe y drop usan `now` (reloj), pero son envolventes cortas que se apagan solas.
2. **Un protagonista**: la palabra que suena. El resto de la línea apoya; el fondo decora. El efecto firma va en el
   fondo o alrededor de la palabra, **nunca encima de la letra activa**.
3. **Como mucho una línea entra y otra sale; nunca dos legibles a la vez ni un hueco vacío** (§2).
4. **Salidas más cortas que entradas** (1/2-2/3 de la entrada) y más simples: toda la línea a la vez, sin escalonar.
5. **Nada nace de cero**: escala mínima de entrada 0,85 (palabra) / 0,6 (partícula), siempre con opacidad.
6. **Hornear lo estático, calcular lo que se mueve**: ni blur ni horneados nuevos en mitad de una animación.
7. **Las partículas y luces solo aportan si reaccionan a la música** (Tetris Effect); la luz reacciona mucho más a menudo
   que la letra (Beat Saber).

## 1. Curvas de la app (`brillomusical/effects.py`)

Hoy cada módulo duplica `_clamp`, `_smooth`, `_out_cubic`, `_out_back` (kinetic, arc, tide, tunnel, cubes…).
**Hecho**: ya están en `effects.py` (con test) con estos nombres y fórmulas; importarlas de ahí en los estilos que se
toquen (no crear más copias). `t` se recorta a 0..1 salvo en `spring`.

| Nombre | Fórmula | Uso |
|---|---|---|
| `clamp(v, lo=0, hi=1)` | `max(lo, min(hi, v))` | siempre antes de una curva |
| `smooth(t)` *(existe en arc)* | `t²(3 − 2t)` | rampas de estado (estribillo, final, cruces de capa), anticipación |
| `out_cubic(t)` *(existe)* | `1 − (1 − t)³` | entrada estándar de línea, desplazamientos cortos |
| `out_quint(t)` **nueva** | `1 − (1 − t)⁵` | entrada «fuerte» (≈ `cubic-bezier(0.23,1,0.32,1)`, medido): arranque inmediato, frenada larga. Por defecto en entradas y salidas |
| `in_out(t)` **nueva** | `t<.5: 8t⁴ · si no 1 − (2 − 2t)⁴/2` | algo que ya está en pantalla y va de A a B (≈ `cubic-bezier(0.77,0,0.175,1)`) |
| `out_back(t, c)` *(existe)* | `1 + (c+1)(t−1)³ + c(t−1)²` | llegada con pasada. Pasada máx.: c=0,9 → 3 %, c=1,0 → 4 %, c=1,4 → 7 %, c=1,7 → 10 % |
| `spring(t, r=0.35, z=0.6)` **nueva** | `w=2π/r; s=√(1−z²); 1 − e^(−z·w·t)(cos(w·s·t) + z/s·sin(w·s·t))`, t en segundos | seguimiento físico. z=0,8 → pasada 1,5 %; z=0,6 → 9,5 %, asienta en 0,35 s; z=0,5 → 16 % (solo estilos juguetones) |
| `env(dt, rise, fall)` *(existe)* | lineal arriba, cuadrática abajo | golpes, destellos, toda reacción de un instante |
| `bump(t)` **nueva** | `sin(π·t)` | ida y vuelta (acelerón, fogonazo, respiración de una fase) |
| `jit(i, salt=0)` **nueva** | `(i·0.6180339 + salt·0.7548777) % 1` | aleatorio determinista por índice (ya se usa a mano en `cubes.debris`) |
| `stagger(i, n, span)` **nueva** | `span · (1 − (1 − k/max(1, n−1))²)`, k = i − 0,35·jit(i) en los intermedios | retrasos que se acortan (span 0,3, n=6: 0 · 0,11 · 0,19 · 0,25 · 0,29 · 0,30 s): ola, no metrónomo |

Prohibido: `ease-in` puro en entradas (arranca tarde justo cuando se mira), lineal salvo en movimiento continuo
(anillos, marquesina, barridos de karaoke) y curvas inventadas a ojo.

## 2. Tiempos de la palabra y de la línea

Elenco: **Lead** = palabra que suena · **Support** = pendientes y cantadas · **Decoración** = fondo, partículas, luces
(solo opacidad/escala) · **Estático** = velo de lectura y marco. Una sola entrada por contenedor: si la línea entra con
movimiento, las pendientes solo aparecen (sin otro vuelo encima).

| Fase | Valor | Curva |
|---|---|---|
| Entrada de línea | ≤ 0,30 s la línea entera; escalonado **60-90 ms por palabra** (gaps decrecientes); desplazamiento ≤ 0,35 em | `out_quint` + `stagger` |
| Opacidades de referencia | activa 1 (escala 1,02) · pendientes 0,40-0,50 · cantadas 0,25-0,55 | — |
| Anticipación | gesto previo **60-120 ms antes** del inicio (60 ms si dura < 0,15 s): escala 0,96 o +0,04 em en sentido contrario; alfa sube a la de activa | `smooth` |
| Activación | color de la palabra en ~0,10 s; movimiento al sitio en 0,18-0,25 s | `out_quint` |
| Escalonado por letra | **20-40 ms por letra**, como mucho `min(0.18, 0.5·dur)` en total | `stagger` sobre letras |
| Sobrepaso | 1,04-1,08 y asentamiento en 200-300 ms, **solo en la palabra del golpe** o en la activa de estilos juguetones | `out_back(c=1.0-1.4)` o `spring(z=0.6-0.8)` |
| Seguimiento | partes sueltas (sombra, rastro, chispa) 40-80 ms detrás del cuerpo | `spring` / `out_cubic` |
| Enfriado a «cantada» | 0,20-0,30 s tras su fin | `smooth` |
| Salida de línea | 0,16-0,22 s (1/2-2/3 de la entrada; × 0,6 si la línea dura < 1 s); toda a la vez | movimiento `out_quint`, alfa `(1 − t)²` |

La anticipación respeta la dirección: si va a subir, primero baja un poco; si va a crecer, primero encoge. Todo es
función de `tw = pos − t_palabra`: la fase previa es `tw ∈ [−0.12, 0)`.

### Cruce entre líneas (obligatorio)

- La salida **empieza antes** de que entre la nueva: `t0 = min(inicio_nueva, max(fin_vieja + 0.10, inicio_nueva − 0.25))`.
  Si hay silencio entre ambas, la vieja se va antes y la nueva llega a un escenario limpio.
- Si la siguiente llega antes de que acabe la salida, **se acelera la salida** (termina en ≤ 0,12 s desde ese momento,
  desde su valor actual), nunca se corta.
- Legibilidad: la nueva no pasa de alfa 0,4 hasta que la vieja está por debajo de 0,2 (patrón `cubes.GAP` /
  `tunnel.WAIT`: 0,12-0,15 s). La vieja es invisible como tarde 0,22 s después de `t0`.
- Nunca un fotograma vacío: entre el fin de la salida y la primera pendiente visible ≤ 1 fotograma (≈ 20 ms).
- Si la línea cambia a mitad de su entrada, se **componen** los factores (alfa = entrada(edad) × (1 − salida)): sale
  desde donde estaba.
- Salto (`idx` no consecutivo o |Δpos| > 0,5 s en un fotograma): sin línea vieja; la actual aparece en su estado de
  `pos` con un fundido de 0,12 s. Hacia atrás igual. Instrumental (`win.in_gap()`): la escena sigue, la letra se apaga.

## 3. Capas de profundidad

| Capa | Paralaje con `arc.camera()` | Contenido | Coste |
|---|---|---|---|
| Fondo lejano | ×0,25-0,3 y zoom `min(1.04, zoom)` | cielo, nebulosa, degradados, viñeta | horneado con margen `ceil(0.024·max(w,h))` |
| Medio | ×0,5-0,6 | ciudad, paredes, siluetas; versión «estribillo» horneada aparte y fundida por `a.chorus` | horneado |
| Cerca | ×1,0 | suelo, anillos, lo que reacciona al golpe | sprites/horneados por pieza |
| Letra | **0** (no se mueve con la cámara) | velo + línea vieja + línea nueva | pixmap por palabra |
| Primer plano decorativo | ×1,3 | restos, partículas grandes, polvo | ≤ 26 piezas; alfa ≤ 0,35 sobre la zona de la letra |

Legibilidad siempre: velo horneado detrás de la letra (opacidad 0,30-0,55 según `lift`); la que suena con contraste
≥ 4,5:1 sobre el color real del velo (`color.contrast`), ideal 7:1; cantadas ≥ 3:1. Fondo claro o muy movido: placa o
sombra de 1-2 px horneada en el pixmap de la palabra. Las cantadas pueden llevar un desenfoque leve (~1,5 px, Apple
Music) **solo horneado** en su pixmap «sung», nunca por fotograma.

## 4. Reacción a la música (`arc.read()`)

- **Golpe** (`a.beat`, env 0,04/0,25): **un solo canal fuerte por estilo** (ola del suelo, acelerón, destello de luces o
  escala de la que suena ≤ +10 %, como `kinetic.BEAT`); los demás ≤ 30 % de ese. Temblor y destello de ≤ 2 fotogramas.
  Prohibido el temblor de toda la letra y los fogonazos de pantalla completa en cada golpe (≤ 0,18 de opacidad y
  ≤ 3 por segundo: fotosensibilidad).
- **Energía** (`a.energy`): velocidad y densidad, no brillo bruto. Velocidades por fase acumulada (`advance`), nunca
  multiplicando `pos` por algo que cambia (eso salta).
- **Drop** (`now − win.drop_t`, `a.drop`): el momento firma, **1,2-1,8 s** en tres fases. Llega sin aviso, así que la
  anticipación va dentro: 0-0,12 s **recogida** (zoom −1,5 %, escena −15 % de luz, partículas hacia el centro);
  0,12-0,40 s **impacto** (fogonazo ≤ 0,18 de ≤ 2 fotogramas, ráfaga, zoom +3,5 % que ya da `camera`); 0,40-1,6 s
  **cola** (`out_cubic`/`spring` que devuelve todo a su sitio, restos que se posan). La letra no se derrumba: el drop es
  del escenario. Un segundo drop a menos de 4 s del anterior va a la mitad de fuerza.
- **Estribillo** (`a.chorus`, rampa 0,6/1,2 s): escena más llena: densidad ×1,5-2, entra el segundo color, capa «alta»
  fundida por opacidad (patrón torres/torres altas de Cubos), giro o velocidad mayor.
- **Final** (`a.outro`): la escena se vacía y apaga: velocidad ×0,3, partículas ×0,3, oscurecer hasta +30 %; la última
  línea se queda y se funde en 1,5-2 s.
- **Evolución**: tres estados visibles **en una foto fija**: estrofa (`lift` ~0,4, penumbra, poco movimiento), estribillo
  (~0,75, lleno) y final (vacío).

## 5. Color con la carátula

Base: `win.rgb` (dominante) y `snap["palette"]`; segunda voz con `color.duet(pal, NIGHT)`; texto con `color.legible`.

- **Acento**: en HLS, L en [0,52, 0,65] y S ≥ 0,60 (como `tunnel._tone`). Carátula gris/negra/blanca (S < 0,18 o L fuera
  de 0,04-0,97): **tono propio del estilo** (cada uno el suyo; no todos ámbar).
- **No teñir toda la escena**: superficies grandes con `color.mix(NIGHT, acento, 0.10-0.22)` (S efectiva ≤ 0,35); el color
  puro solo en la palabra que suena, luces y bordes (≤ 15 % del área).
- **Carátula oscura**: L del acento a 0,58-0,65 y velo algo más claro que el fondo; nunca el fondo entero más claro.
- **Carátula clara/pastel**: L ≤ 0,65 y S ≥ 0,6 (si no, queda lavado); el fondo sigue oscuro salvo estilos de papel
  (`kinetic.PAPER`), donde `legible` va hacia negro.
- **Saturada** (S > 0,85): luces a S 0,85; fondos ≤ 0,35. Evitar rojo y azul puros en contacto directo (vibran).
- **Complementario**: girar el matiz +150° (lo que hace `duet`) y solo para acentos; nunca mezclar dos complementarios al
  50 % (sale gris barro).
- **Verdes y amarillos** (matiz 50°-160°): oscurecer hacia negro da **oliva**. Sombras con giro de matiz: amarillos
  (40°-70°) giran −15° hacia naranja al oscurecer; verde-amarillo (70°-100°) gira +25° hacia esmeralda (≈ 140°). Mezclar
  verdes con un oscuro frío (≈ (5, 12, 14)), no con el `NIGHT` violeta. L ≥ 0,55 en el acento.
- Comprobar con `color.contrast` en el test, no a ojo.

## 6. Rendimiento QPainter

Tope: `tests/test_<clave>.py` mide la ventana entera < 14 ms por fotograma (1280×720, Alta y Ligera, golpe en cada
fotograma). Objetivo propio del estilo: **≤ 8 ms Alta, ≤ 4 ms Ligera**. Lo de abajo marcado «medir» viene de un blog de
Qt de 2009: comprobarlo con el test antes de darlo por bueno.

- **Hornear** fondo, capas, viñeta y degradados radiales en `QPixmap` (ARGB32 premultiplicado) con clave
  `(w, h, colores, win.reserved, dpr, light)` en `vistas.state`; la ventana vacía el estado al cambiar de canción,
  tamaño o estilo.
- **Rápido en Qt**: traslación y escala, `drawPixmap` con opacidad, recorte **rectangular** (barridos de karaoke con
  `setClipRect`, no con trazados), degradado lineal de 2 colores, modos Source/SourceOver. `SmoothPixmapTransform` solo
  donde se nota (escalas y giros en Alta).
- **Sin tirones la primera vez**: ≤ 3 horneados de palabra por fotograma (`tunnel.BAKES`), capa principal en el primer
  fotograma y secundarias en los siguientes (patrón `concrete`/`lamp` de Túnel), prehornear la línea siguiente con lo
  que sobre (`tunnel._prebake`). Nunca hornear al empezar un drop o un estribillo: prepararlo antes.
- **Texto**: `drawText` maqueta en cada llamada; solo dentro de horneados. Cada palabra un pixmap por
  `(texto, px, estado, tinte, dpr)`; si hace falta texto vivo (letra a letra), `QStaticText` (> 2× más rápido, medir).
  Cachés con tope (≤ 90-120 entradas, se vacían al pasarse).
- **Partículas**: pool fijo calculado por índice y `pos` (como `cubes.debris(k, pos, …)`), sin listas que crecen ni
  `random` por fotograma. Topes: ≤ 120 sprites Alta, ≤ 40 Ligera. Estelas por historial de posiciones (función de
  `tw − k·gap`, como `tunnel.trail`), no por acumulación en un lienzo.
- **Luz**: sprite radial 64×64 en caché (`Ctx.sprite`). `CompositionMode_Plus` no está entre lo rápido: **medir**; si
  cuesta, hornear el brillo dentro del sprite y pintar en SourceOver. Bloom falso: reducir a 1/4-1/8, escalar suavizado,
  cachear y pulsar su opacidad (es lo que hace `win.finish.draw_bloom`). Prohibido `QGraphicsBlurEffect`, blur o
  `QImage` por fotograma.
- **Grano**: tesela de 256 px horneada, en mosaico con desplazamiento aleatorio (por `pos`) a ~24 fps, opacidad 3-6 %.
- **Ruido**: value noise en tabla de 256 (`effects.noise`). Perspectiva solo sobre pixmaps (`QTransform.quadToQuad`).
- Pocas pasadas de pantalla completa con alfa (≤ 2 además del fondo); pixmaps grandes con hueco transparente, por
  franjas (`tunnel._ring_at`). Muchos polígonos iguales → pixmap horneado (patrón `blocks` de Cubos).
- **Ligera** = mismo carácter, sin capas caras: misma composición y misma animación de palabra, fondo en una sola imagen
  sin paralaje, partículas ×0,3, sin bloom ni grano ni antialiasing en polígonos, drop en 2D (fogonazo + ráfaga corta).

## 7. Checklist «nivel premium» (por estilo)

Cada casilla se comprueba en capturas (plataforma windows) o en `tests/test_<clave>.py`.

1. [ ] La palabra que suena se distingue al instante en una captura y tiene contraste ≥ 4,5:1 sobre el velo.
2. [ ] Anticipación: el estado en `tw = −0.06` es distinto del reposo (test de la función pura).
3. [ ] Activación en ≤ 0,25 s; sobrepaso 4-8 % solo donde toca, asentado antes de 0,45 s.
4. [ ] Escalonado no uniforme (60-90 ms por palabra, 20-40 ms por letra, gaps decrecientes); línea entera ≤ 0,30 s.
5. [ ] Cruce: barriendo `pos` en pasos de 10 ms, nunca dos líneas con alfa > 0,4 ni un fotograma sin letra.
6. [ ] Salida 1/2-2/3 de la entrada, simultánea, empieza antes de la nueva y se acelera si la nueva llega antes.
7. [ ] Pausa: dos fotogramas con el mismo `pos` y `now` distinto (sin golpes) son idénticos. Salto: sin línea fantasma.
8. [ ] Tres estados distintos en captura: estrofa, estribillo y final.
9. [ ] Drop de 1,2-1,8 s con recogida, impacto y cola; la letra legible durante todo el drop; firma fuera de la letra activa.
10. [ ] Golpe en un solo canal fuerte; la letra no tiembla; fogonazos ≤ 0,18, ≤ 2 fotogramas y ≤ 3 por segundo.
11. [ ] Capas con paralaje (lejano 0,25-0,3, medio 0,5, cerca 1, delante 1,3); la letra quieta respecto a la cámara.
12. [ ] Color probado con 5 carátulas (oscura, clara, saturada, verde/amarilla, gris): sin oliva ni barro, acento L ≥ 0,52.
13. [ ] Test < 14 ms en Alta y Ligera; cachés con tope; ningún horneado nuevo durante drop o estribillo.
14. [ ] Ligera conserva el carácter (misma composición y animación de palabra) en una captura lado a lado.

## 8. Referencias y técnicas

- **Apple Music** (según un estudio de diseño, no oficial): activa opacidad 1 y escala 1,02; siguientes 0,4; pasadas 0,25
  con desenfoque ~1,5 px; transición de línea 0,3 s; color de palabra 0,1 s; no cantada al 50 %.
- **Emil Kowalski** (skills): curvas fuertes, salidas cortas, escalonado no uniforme, una entrada por contenedor,
  interrupción desde el valor actual. **Apple, *Designing Fluid Interfaces*** (WWDC 2018): muelles por amortiguación y
  respuesta (z 0,8-1,0 sobrio; menos solo con impulso). **Disney**: anticipación, seguimiento, arcos, escalonado.
- **Tetris Effect / Beat Saber**: partículas solo si reaccionan; la luz reacciona más a menudo que la letra.
- **Referencias por estilo** (para cada programador): Wild Style, Drive, Matrix, Ōkami, Saul Bass, Infinity War al revés,
  Hokusai, Sainte-Chapelle, Kubo, Tetris Effect, Broadway, Street Fighter K.O., Spider-Verse, el holograma de Leia, Solari,
  Flower, Mad Max, Kirby's Epic Yarn, el eclipse de 2017, los farolillos de Enredados, Jarre, Jamie Reid, Frozen,
  Sin City, Dark Side of the Moon, Iron Man, el Stargate de 2001 y Kung Fury.

## 9. Acordado tras la discusión (Lógica y Optimización; manda sobre lo anterior)

- **Cruce común en `arc.py`** (con test): `arc.pair(times, ends, pos)` → (vieja, nueva), con la nueva pintada desde
  `t0`; `arc.crossfade(pos, fin_vieja, inicio_nueva)` → (alfa_vieja, alfa_nueva); `arc.cross_start`; y
  `arc.seek_fade(st, pos)` para los saltos (vieja = 0 y nueva × fundido). `ends[i]` = `lines[i]["end"]` o, si no hay,
  el inicio de la siguiente. Ese alfa de línea **multiplica** la entrada por palabra. No reimplementarlo en cada estilo.
- **Instrumental** (hueco ≥ 12 s): la vieja empieza a irse en `fin + 1.8`, antes de que `in_gap` corte la letra. Ahí sí
  puede quedar el escenario sin letra. **Última línea**: alfa = `1 − smooth((pos − fin − 1.0) / 1.8)`.
- **Drop repetido**: `arc.read` ya da la mitad de fuerza si llega < 4 s después del anterior. No repetirlo en el estilo.
- Fases acumuladas: avanzar solo si `0 < dpos < 0.1`.
- Pausa (casilla 7): sin golpes, sin drop y sin cambio de ambiente.
- Los fogonazos por **cambio de línea** también cuentan en el tope de 3 por segundo (rap).
- **Tildes**: pad vertical = `max(6, ceil(0.22·px))`, línea base en `pad + ascent`; el recorte de karaoke usa la caja del
  pixmap, no `fm.height()`. Test: hornear «ÁÉÍÓÚÑ» y comprobar que la fila 0 del pixmap es transparente.
- **Cachés**: al pasarse del tope, quitar la más antigua (`cache.pop(next(iter(cache)))`) o las líneas fuera de
  idx−1..idx+1. **Nunca `clear()` entero** (da tirones justo al cambiar de línea).
- **Precalentado**: prehornear la línea idx+1 desde `inicio − 1.0 s`; la salida reutiliza pixmaps ya hechos (nunca uno
  nuevo en el fotograma del cambio); capas de estribillo y drop, una por fotograma en los ~10 primeros fotogramas.
- **Medir tiempos**: el mínimo de 5 tandas de 10 fotogramas (la contención solo suma). Además, un barrido con
  `playing=True` cada 16 ms cruzando un cambio de línea: 2.ª pasada máx. por fotograma < 14 ms·FACTOR_CI; 1.ª < 25 ms·FACTOR_CI.
  Con varios agentes a la vez, cada uno pasa solo su `tests/test_<clave>.py`.
- **Ligera**: sin Antialiasing ni SmoothPixmapTransform, sin fogonazos `CompositionMode_Plus` a pantalla completa. Si el
  Governor cambia de calidad, no rehornear todo en un fotograma (repartir).
