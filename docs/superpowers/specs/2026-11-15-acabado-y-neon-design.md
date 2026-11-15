# Capa de acabado y estilo Neón — diseño

Fecha: 2026-11-15. Estado: pendiente de aprobación del usuario.

## Por qué

El usuario ve los estilos de letra «simples» y pide mejoras visuales; acepta estilos nuevos.
La ronda de agentes encontró la causa: el «halo» actual son 4 copias del texto a ±2 px (un contorno, no luz),
Latido y Cinta tienen fondos planos, Nueva York casi no usa el color de la portada y en Constelación todo
está en un mismo plano.

## Objetivos

1. Una capa de acabado común que suba el nivel de los cuatro estilos actuales sin rediseñarlos.
2. Un estilo nuevo, **Neón**.

No entra ahora: Órbita y Aurora (después, cada uno con su diseño), Modo fiesta, mando y paneles.
Sería un fracaso: que la letra se lea peor, que un equipo normal a 1080p caiga a calidad Ligera por culpa del
acabado, o destellos molestos.

## Caminos considerados

- A. Pulir cada estilo por separado: lento y los estilos siguen sin parecer familia.
- B. Solo un estilo nuevo: los cuatro actuales se quedan igual.
- **C. Capa común + estilo nuevo (elegido por el usuario):** una pieza mejora todo y Neón nace con ella.

## Capa de acabado

Siempre encendida, sin ajuste ni nombre visible. En calidad Ligera se apaga (queda el halo actual).

| Pieza | Qué hace | Cómo |
|---|---|---|
| Resplandor | Luz real en la palabra que suena | Imagen aparte por palabra: el texto teñido con el color, reducido a 1/4 y ampliado suave. Caché propia (no la de etiquetas). Se pinta en modo aditivo solo en su rectángulo, opacidad 0,35 + 0,25 × golpe. Nunca se desenfoca por fotograma. |
| Viñeta | Oscurece las esquinas y centra la mirada | Imagen en caché, 0 en el centro y 0,45 en las esquinas; +6 % con el golpe. |
| Grano | Textura de cine | El mosaico que ya usa Nueva York, alfa 0,05. Apagado por encima de ~4 MP. |
| Paralaje | Profundidad | Deriva lenta automática (no sigue al ratón): fondo ±6 px, texto 0. Se congela en pausa. |
| Golpe | Más reacción a la música | Escala máxima 1,03 en la palabra que suena y pulso del resplandor. |
| Color | La portada manda más | Tres tonos de la portada: base, acento (matiz +30°) y sombra. El texto sigue blanco; el color va en la luz. |

Grano y viñeta ya existen dentro de Nueva York: se sacan a la capa común, no se duplican.
La capa se pinta una vez por fotograma, después del estilo y de la transición de Loco y antes de avisos, paneles y rueda.

Ajuste por estilo:

- **Constelación:** resplandor en la palabra actual; paralaje entre fondo y estrellas.
- **Latido:** resplandor y viñeta; pendiente a 0,35 y línea anterior a 0,25 (hoy las dos a 0,45).
- **Cinta:** fondo claro, así que no hay resplandor aditivo: sombra suave bajo la cinta, viñeta a 0,25 y grano a la mitad.
- **Nueva York:** resplandor de la palabra actual con el color de la portada; su grano y viñeta pasan a ser los comunes.

## Neón

Cada palabra es un tubo de neón que se enciende al cantarse.

```
        (fondo casi negro, teñido de la portada)

      ╭─────────────────────────────────────╮
      │   NO   ME   DIGAS   QUE   NO        │   ← línea que suena, centrada, máx. 2 filas
      ╰─────────────────────────────────────╯      apagadas: trazo fino tenue · encendidas: núcleo blanco + halo
 ───────────────────────────────────────────────  ← horizonte (62 % del alto)
          ɴᴏ  ᴍᴇ  ᴅɪɢᴀs  ǫᴜᴇ  ɴᴏ                  ← reflejo borroso que ondula y se desvanece
```

- **Fondo:** la portada llevada a casi negro (luminosidad 0,06), con viñeta y grano de la capa común.
- **Letra:** Bahnschrift (viene con Windows; sin archivos nuevos en el .exe), mayúsculas, 0,13 × alto, una línea
  centrada en 2 filas como mucho (mismo ajuste de filas que Latido).
- **Tubo en tres capas:** núcleo casi blanco, halo corto intenso y halo largo suave del color de la portada.
  Apagado: trazo fino del color al 0,22. El color se fuerza a saturación ≥ 0,7 y luminosidad ≥ 0,55 para que
  una portada gris no dé un neón apagado. Estribillo: color de acento.
- **Encendido:** tartamudeo de 0,2 s (destello, caída, destello, estable), distinto por palabra con una semilla.
  El halo llega 0,03 s después. Sale de la posición de la canción: pausa y saltos dan siempre el mismo dibujo.
- **Después:** la palabra cantada baja a 0,55; la línea anterior se apaga con un parpadeo final.
- **Golpe:** el halo crece un 8 % y brilla un 25 % más; el tubo no cambia de tamaño.
- **Drop:** apagón de 0,08 s y vuelta con sobrebrillo, una sola vez.
- **Reflejo:** el halo de la línea volteado bajo el horizonte, al 0,28 con degradado a cero, con ondas de 2–3 px
  que crecen con el golpe. Se hornea una vez por línea.
- **Seguridad visual:** como mucho un parpadeo completo cada 0,35 s, y la palabra que suena nunca baja de 0,3.
- **Casos:** sin letra, anuncio, instrumental y cuenta atrás se comportan como en Latido. Letra sin tiempos por
  palabra: se enciende la línea entera. Coros y segunda voz: más pequeños y con el color de la voz.
- **Ligera:** sin reflejo, sin ondas y sin halo largo; el encendido se queda.

Registro: Neón aparece en la rueda, la bandeja, el atajo L, Loco y Automático (el mando del móvil no tiene
control de estilo: no se toca). Textos: «Neón», aviso «Estilo: Neón».
Sitios (según Lógica): `kinetic.py` (STYLES, STYLE_NAMES, GENRES), `constellation.py` (reparto en `_paint`,
limpieza de cachés al cambiar de estilo, tecla B), `panels.py` (vista del carrusel), `tests/test_kinetic.py`,
`tests/test_loco.py` y `README.md`.

## Decisiones del Capitán (revísalas)

- **Automático:** electrónica, dance, house, EDM, synth y disco pasan a Neón; pop, latino y rock siguen en Latido.
- En Neón la tecla B sigue cambiando el fondo general (como hoy en Cinta y Latido), pero no se nota hasta
  salir de Neón: su fondo oscuro es parte del estilo.
- En «Sonó antes», Neón reutiliza la vista del altavoz de Latido (sin dibujo nuevo por ahora).
- Paralaje por deriva automática, no por ratón (más de 8 px marea).
- Fuente de Windows en vez de una fuente descargada.
- Fuera de esta versión: tubo «fundido» que chisporrotea, soportes y cables del letrero, lluvia y niebla.
  Se pueden añadir después si Neón gusta.

## Código y pruebas

- `brillomusical/neon.py` (sin Qt): parpadeo y brillo por palabra, color del tubo. `tests/test_neon.py`.
- `brillomusical/finish.py` (Qt): grano, viñeta, resplandor y su caché.
- `constellation.py`: `_neon`, llamada a la capa en `paintEvent`, resplandor en cada estilo.
- Pruebas: lógica de `neon.py` (determinista, 0..1, 0 o 1 palabras, duración 0); el arnés sin pantalla que ya
  existe recorre todos los estilos en Alta y Ligera; Ligera no pinta la capa; se actualiza el ciclo de estilos
  de `test_kinetic.py`.
- Presupuesto: acabado ≤ 1,5 ms y Neón ≤ 4 ms por fotograma a 1080p (son estimaciones: se miden al terminar).
- Build: sin cambios.

## Queda a criterio de quien lo programe

Valores finos de curvas y opacidades, tamaño de las cachés, y qué se hornea dentro del fondo para ahorrar mezclas.
