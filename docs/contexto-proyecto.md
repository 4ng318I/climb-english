# Climb English — contexto del proyecto

## Qué es

PWA para que una niña de 10 años, española, aprenda inglés **desde cero hasta el A1 jugando**.
Hilos: escalada, manualidades y música. HTML, CSS y JS a pelo, sin framework ni compilación;
va sin conexión y no manda nada fuera. Todo el contenido en `data/`, nunca en el código.

- Repositorio público: `github.com/4ng318I/climb-english` · rama única `main`
- App: `https://4ng318i.github.io/climb-english/` (GitHub Pages, **en subcarpeta**)
- Rutas: contenido en `data/` (`blocks/`, `grammar.json`, `medals.json`,
  `ui-strings.json`), lógica en `js/core/`, pantallas en `js/screens/`, juegos en
  `js/games/`, herramientas y pruebas en `tools/`

## Estado hoy (25-12-2026)

8 etapas · 26 bloques · 426 palabras · 312 frases (156 del camino + 156 de práctica) ·
124 fichas de gramática (26 reglas + 98 trucos) · 41 medallas · 13 canciones.
`VERSION = 34` en `sw.js`.

La niña **ya la usa a diario en su tablet**. Las etapas 1-7 son el camino A1; la 8, «Más allá
de la cima», es material de más para cuando llegue arriba.

## Reglas vigentes

- **El progreso guardado no se toca.** Una sola clave, `climbenglish:progress`, `SCHEMA = 2`.
  No se renombran ni borran ids: solo se añaden. `tools/test_progress.py` es la puerta antes
  de cada push, y si falla se corrige el contenido, no el test.
- **Ritmo:** 8 palabras y 3 frases nuevas al día; 3 palabras o 1 frase por sesión. Leitner de
  5 cajas a 1, 2, 4, 8 y 16 días. Fichas: 1 regla y 2 trucos al día.
- **Regla de las 3k:** la frase *k* del camino solo usa palabras entre las primeras *3k* del
  bloque. **La voz solo dice inglés:** lista cerrada de banco, canciones y
  `data/speakable-extra.json` (hoy `climber` y `reader`).
- **La voz es la autoridad; la grafía es una muleta.** Letras españolas, sin alfabeto
  fonético, sin vocales dobles, sin `r` final. Donde la grafía no llega, la ficha lo reconoce
  y manda al altavoz en vez de inventar.
- **Cada afirmación tiene que ser verdadera:** ella se lo cree todo y nadie puede corregirla.
  Nunca «mal» ni ✗, sin jerga gramatical, sin deberes ni rachas que castiguen.
- **Repositorio público:** ningún dato personal suyo en código, comentarios, JSON, README ni
  commits. Ojo con `docs/img/`: las capturas llevan el nombre dibujado dentro.

## Decisiones recientes que conviene recordar

- **El reto del bloque:** al empezar un bloque sin tocar, se le ofrece demostrar que ya se lo
  sabe. Bloque entero, 3 opciones, un intento, 80 % para pasar; lo acertado entra en caja 1 y
  no gasta el cupo del día. Nació porque traía los números y los colores de clase.
- **Los juegos crecen** con lo que sabe (escalones a las 35, 80 y 150 palabras) y a la vez
  bajan las partidas por sesión, de 4 a 3, para que siga durando de 5 a 10 minutos.
- **Puntería:** ella ve sus aciertos acumulados (solo suben) y una frase, nunca un porcentaje.
  En Mayores están los números de verdad, el buscador para **oír cualquier palabra** sin
  desbloquearla, y el aviso de cuánto se han quedado **atrás los trucos**: a 4 bloques de
  distancia toca subir el cupo de 1+2 al día (aún sin tocar).

## Cómo se trabaja

Commit local al terminar cada bloque de cambios; **el push lo hace él**. `VERSION` en `sw.js`
sube **+1 en cada commit** que toque archivos servidos. `validate.py` siempre, `--solo=` del
E2E para lo que se toque, batería completa solo antes de publicar. Y decir en una línea si lo
hecho está **en GitHub o solo en local**.

## Relación con los otros proyectos

`4ng318i.github.io` sirve varias apps suyas (entre ellas **Deutsch_B2**, de la que se copian
los patrones de esta). Comparten origen y, por tanto, localStorage y cachés: por eso cada
clave y cada caché llevan el prefijo `climbenglish` y el service worker **solo borra las
suyas**. Romper esto deja a la otra app sin copia offline.

## Pendiente

Las **canciones** las elige él. Y el nombre de la niña sigue en el **historial de git** de
commits antiguos: reescribirlo es decisión suya.
