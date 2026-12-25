# Climb English — notas para Claude

PWA en HTML/CSS/JS **sin framework ni build** para que una niña de 10 años, española y sin
inglés previo, llegue al A1 jugando. Vive en `github.com/4ng318I/climb-english` y se sirve en
GitHub Pages desde **una subcarpeta**: `https://4ng318i.github.io/climb-english/`.
Rama única: `main`. Todo el contenido está en `data/`, nunca en el código.

## Lo primero: no perder el progreso

La niña **ya la usa en su tablet**. Su progreso vive en una sola clave de localStorage
(`climbenglish:progress`, `SCHEMA = 2` en `js/core/store.js`).

- No se tocan `KEY`, `APP`, `SCHEMA`, `MIGRATIONS` ni el prefijo de claves.
- No se renombran ni se borran ids existentes de palabra, frase, ficha, medalla, bloque o
  etapa, ni se cambia su `block`. **Solo se añaden ids nuevos.**
- `python tools/test_progress.py` es la puerta: monta progresos realistas con el contenido de
  `origin/main` y los abre con el contenido nuevo. **Si falla, se corrige el contenido, no el
  test.** Pásalo antes de cada push.

Todas las apps de `4ng318i.github.io` comparten origen y localStorage (por ejemplo
Deutsch_B2), por eso cada clave y cada caché llevan el prefijo `climbenglish` y el service
worker **solo borra las suyas**.

## Cifras de ahora mismo

8 etapas · 26 bloques · 426 palabras · 312 frases (156 del camino + 156 de práctica) ·
124 fichas (26 reglas + 98 trucos) · 41 medallas · 13 canciones. `VERSION = 34` en `sw.js`.

Ritmo: 8 palabras y 3 frases nuevas al día; 3 palabras o 1 frase por sesión
(`DAILY`/`NEW_WORDS` en `js/core/path.js`). Repaso Leitner de 5 cajas, a 1, 2, 4, 8 y 16 días
(`GAPS` en `js/core/srs.js`). Fichas: 1 regla y 2 trucos al día (`AL_DIA` en
`js/screens/grammar.js`).

## Reglas del contenido (las impone `tools/validate.py`)

- **Regla de las 3k:** la frase *k* del camino de un bloque solo usa palabras entre las
  primeras *3k* de su lista `words`. Ordena las palabras para que se cumpla.
- **El texto manda:** toda palabra del texto inglés de una frase tiene que estar en el banco,
  de ese bloque o de uno anterior. No basta con la lista `words`.
- **Grafía en letras españolas**, nunca alfabeto fonético. Sin vocales dobles. La `r` final no
  se escribe (`car` → `ca`) y la vocal de *bird* se escribe `er`. Una frase tiene que escribir
  cada palabra **igual que su ficha**.
- **La voz solo dice inglés.** `speak()` solo pronuncia palabras del banco, de las canciones o
  de `data/speakable-extra.json` (hoy: `climber`, `reader`). Esa lista es para inglés legítimo
  fuera del camino, **nunca para callar al validador**. La misma regla vive en
  `js/core/speech.js` (`isEnglish`) y en `validate.py`: si tocas una, toca la otra.
- **Juegos de las fichas:** las preguntas sueltas declaran en `say` qué inglés dice la voz; la
  respuesta no se lee nunca. Ninguna opción empieza por «Sí,» o «No,», y no hay repetidas.
- 12 frases por bloque: 6 del camino y 6 con `"extra": true`. Emoji sin repetir dentro del
  bloque. `pos` ∈ nombre, acción, cualidad, número, palabrita, persona, saludo, pregunta, día.

## Cómo se escribe para ella

La **voz es la autoridad** y la grafía solo una muleta visual: se dice «suena parecido a»,
nunca «se dice así». Donde la grafía no llega (vocal larga, la u de *good*), la ficha lo
reconoce y la manda al altavoz en vez de inventar una grafía falsa. Nada de jerga gramatical.
Nunca «mal» ni ✗: primero lo que hizo bien. Cada afirmación tiene que ser **verdadera**: ella
se lo cree todo y nadie en casa puede corregirla.

## Órdenes

| Orden | Para qué |
|---|---|
| `python tools/validate.py` | Valida `data/`. Rápido, pásalo siempre. |
| `python tools/test_progress.py` | **La puerta antes de publicar contenido.** |
| `python tools/test_validate.py` | Prueba el validador al revés, sobre una copia temporal. |
| `python tools/check_version.py` | Dice si hace falta subir `VERSION`. |
| `python tools/test_check_version.py` | Prueba lo anterior y el hook. |
| `python tools/e2e.py` | Batería completa en Chromium (unos minutos). |
| `python tools/e2e.py --solo=X` | Una sección: `tandas`, `gym`, `lagartija`, `migracion`, `voz`, `reto`, `juegos`, `punteria`, `intruso`. |
| `python tools/screenshots.py` | Regenera `docs/img/`. Nunca con un nombre real dentro. |

En un clon nuevo: `git config core.hooksPath .githooks`. El hook bloquea el commit si cambia
un archivo servido sin subir `VERSION`, y pasa el validador.

## Publicar

- **Sube `VERSION` en `sw.js` en +1 en CADA commit** que toque archivos servidos (js, css,
  data, html). El hook compara con `origin/main`, que avanza con cada push, así que una sola
  subida bloquearía el segundo commit.
- Commit local al terminar cada bloque de cambios, sin que lo pida. **El push lo hace él.**
- Rutas siempre relativas: con `/` delante se rompe en la subcarpeta de Pages.
- El repositorio es **público**: ni el nombre de la niña ni datos suyos en código,
  comentarios, JSON, README ni mensajes de commit. Ojo con `docs/img/`: las capturas llevan el
  nombre **dibujado dentro**, así que cambiar `screenshots.py` no basta, hay que regenerarlas.

## Ahorro de tokens

- No leas el repo entero: `validate.py` ya te da las cifras, y `git log --oneline -15` el
  estado. Lee un bloque de `data/blocks/` solo si vas a tocarlo.
- **Usa `--solo=` para lo que toques.** La batería completa solo antes de publicar o ante un
  cambio grande; cuesta minutos y repetirla por cada retoque es tiempo tirado.
- Para contenido nuevo, escribe un script en el scratchpad y deja que el validador te corrija:
  sale más barato que revisarlo a ojo frase por frase.
- Di en una línea, al empezar la respuesta, si lo hecho **está en GitHub o solo en local**.
- Al terminar: resumen corto. El historial detallado va en el README, no aquí.
