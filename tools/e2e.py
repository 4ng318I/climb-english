"""Prueba de extremo a extremo en Chromium (Playwright).

Comprueba lo que de verdad importa cuando la app vive en una tablet junto a otras
apps publicadas en el mismo sitio de GitHub Pages:

  - la app se sirve desde una subcarpeta, como en 4ng318i.github.io/climb-english/;
  - solo escribe claves de localStorage con su prefijo;
  - su service worker no borra las cachés de otras apps del mismo origen;
  - la copia de seguridad lleva nombre de app y versión, y rechaza archivos ajenos;
  - se puede borrar el progreso y empezar de cero;
  - funciona sin conexión;
  - al publicar una versión nueva, la recoge sola al volver a abrirla.

Uso (desde la carpeta del proyecto):  python tools/e2e.py
Requiere:  pip install playwright  &&  python -m playwright install chromium
"""
import functools
import http.server
import json
import os
import pathlib
import random
import re
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "/climb-english/"          # subcarpeta, igual que en GitHub Pages
OTRA_CACHE = "deutschb2-v2"       # caché de otra app del mismo origen
OTRA_CLAVE = "deutschb2:progress"
SCHEMA = int(re.search(r"export const SCHEMA = (\d+);",
                       (ROOT / "js" / "core" / "store.js").read_text(encoding="utf-8")).group(1))
TOPE_PALABRAS = int(re.search(r"words: (\d+),",
                              (ROOT / "js" / "core" / "path.js").read_text(encoding="utf-8")).group(1))
sys.stdout.reconfigure(encoding="utf-8")

fallos = []


def plano(t):
    """Un texto de varias lineas en una sola, para los mensajes."""
    return " ".join(str(t).split())


def check(cond, msg):
    print(("  OK    " if cond else "  FALLO ") + msg, flush=True)
    if not cond:
        fallos.append(msg)


def _watchdog():
    print("FALLO: la prueba se ha quedado colgada (mas de 6 minutos)", flush=True)
    os._exit(2)


class Handler(http.server.SimpleHTTPRequestHandler):
    """Sirve el proyecto bajo /climb-english/ y puede fingir una version nueva."""

    publicaciones = 0   # cada +1 es una version publicada en el servidor

    def log_message(self, *a):
        pass

    def translate_path(self, path):
        path = path.split("?")[0].split("#")[0]
        if path.startswith(BASE):
            path = "/" + path[len(BASE):]
        return super().translate_path(path)

    def do_GET(self):
        limpio = self.path.split("?")[0]
        if limpio == BASE + "__seed.html":
            # Pagina vacia del mismo origen, para sembrar datos antes de cargar la app.
            return self._enviar(b"<!doctype html><meta charset=utf-8><title>seed</title>", "text/html")
        if Handler.publicaciones and limpio.endswith("/sw.js"):
            texto = (ROOT / "sw.js").read_text(encoding="utf-8")
            v = int(re.search(r"const VERSION = (\d+);", texto).group(1))
            texto = texto.replace("const VERSION = %d;" % v, "const VERSION = %d;" % (v + Handler.publicaciones))
            return self._enviar(texto.encode("utf-8"), "text/javascript")
        return super().do_GET()

    def _enviar(self, body, tipo):
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


SEMBRAR = """() => {
  localStorage.setItem('deutschb2:progress', '{"v":1,"items":{"anf-01":{"box":3}}}');
  localStorage.setItem('deutschb2:settings', 'x');
  return caches.open('deutschb2-v2').then(c => c.put('/Deutsch_B2/index.html', new Response('Deutsch B2')));
}"""


# Los ids del bloque 1, para sembrarlo entero como aprendido.
BLOQUE1 = ["w-hello", "w-i", "w-am", "w-you", "w-are", "w-good", "w-my", "w-name", "w-friend", "w-please", "w-thank-you", "w-yes", "w-no", "w-goodbye", "w-morning", "w-night"]

SEMBRAR_PALABRAS = """(() => {
  // Progreso completo de una alumna que ya lleva unos dias: con esto se puede entrenar.
  const w = {}, ids = ['w-hello','w-i','w-am','w-you','w-are','w-goodbye','w-yes','w-no','w-please','w-name'];
  for (const id of ids) w[id] = { box: 2, learned: '2026-11-01', due: '2026-11-05',
    last: '2026-11-02', ok: 3, seen: 4, said: 0, written: 0 };
  localStorage.setItem('climbenglish:progress', JSON.stringify({
    v: 2, created: '2026-11-01',
    settings: { name: 'Alumna', dark: true, mic: false, voice: 'en-GB', rate: 0.85, forceVoice: false },
    words: w,
    sentences: { 's-hello-i-am': { box: 2, learned: '2026-11-01', due: '2026-11-05',
      last: '2026-11-02', ok: 2, seen: 3 } },
    grammar: {}, songs: {}, days: [], medals: {},
    stats: { sessions: 4, silly: 0, said: 0, written: 0, reviews: 0, freeGames: 0,
             perfect: 0, streak: 0, bestStreak: 0, games: {} },
    ui: { flipped: {}, stageSeen: 0, rot: 0, lastNew: 'words', blocksSeen: [] },
    lastVisit: '2026-11-02', lastExport: null,
  }));
})();"""


def claves(page):
    return sorted(page.evaluate("() => Object.keys(localStorage)"))


def caches_de(page):
    return sorted(page.evaluate("async () => await caches.keys()"))


def sw_listo(page):
    page.wait_for_function("() => navigator.serviceWorker.controller !== null", timeout=30000)


def entrar(page, url, nombre="Alumna"):
    """Pasa la bienvenida (nombre + explicacion del ritmo) hasta el panel."""
    page.goto(url)
    page.wait_for_selector("#who, .play-big", timeout=25000)
    if page.locator("#who").count():          # bienvenida: solo la primera vez
        page.fill("#who", nombre)
        page.click("#start")
        page.wait_for_selector("#go")
        page.click("#go")
    page.wait_for_selector(".play-big", timeout=25000)


# Un progreso REAL del esquema 1: sin los contadores nuevos, con medallas conseguidas,
# palabras en varias cajas y días jugados. Es lo que tiene la tablet antes de actualizarse.
PROGRESO_V1 = {
    "v": 1,
    "created": "2026-11-10",
    "settings": {"name": "Alumna", "dark": True, "mic": False, "voice": "en-GB",
                 "rate": 0.85, "forceVoice": False},
    "words": {
        "w-hello": {"box": 5, "learned": "2026-11-10", "due": "2026-12-01", "last": "2026-11-15",
                    "ok": 9, "seen": 11, "said": 3, "written": 2, "moved": "2026-11-15"},
        "w-i":     {"box": 3, "learned": "2026-11-10", "due": "2026-11-23", "last": "2026-11-19",
                    "ok": 5, "seen": 7, "said": 2, "written": 0},
        "w-am":    {"box": 1, "learned": "2026-11-19", "due": "2026-11-20", "last": "2026-11-19",
                    "ok": 1, "seen": 3, "said": 0, "written": 1},
        "w-you":   {"box": 4, "learned": "2026-11-11", "due": "2026-11-27", "last": "2026-11-19",
                    "ok": 6, "seen": 6, "said": 1, "written": 0},
        "w-are":   {"box": 2, "learned": "2026-11-18", "due": "2026-11-21", "last": "2026-11-19",
                    "ok": 2, "seen": 4, "said": 0, "written": 0},
    },
    "sentences": {
        "s-hello-i-am": {"box": 3, "learned": "2026-11-12", "due": "2026-11-24",
                         "last": "2026-11-20", "ok": 4, "seen": 5},
        "s-my-name-is": {"box": 1, "learned": "2026-11-20", "due": "2026-11-21",
                         "last": "2026-11-20", "ok": 1, "seen": 1},
    },
    "grammar": {"g-i-am": {"seen": "2026-11-14", "plays": 2}},
    "songs": {"happy": {"unlocked": 3, "day": "2026-11-20"}},
    "days": [
        {"date": "2026-11-15", "newWords": 6, "newSentences": 2, "wordSessions": 2,
         "sentenceSessions": 2, "minutes": 9, "grammar": 1},
        {"date": "2026-11-19", "newWords": 3, "newSentences": 1, "wordSessions": 1,
         "sentenceSessions": 1, "minutes": 7, "grammar": 0},
        {"date": "2026-11-20", "newWords": 6, "newSentences": 2, "wordSessions": 2,
         "sentenceSessions": 2, "minutes": 12, "grammar": 1},
    ],
    # La última no existe en el catálogo: una medalla ganada no se puede perder ni aunque
    # desaparezca de data/medals.json.
    "medals": {"first-word": "2026-11-10", "words-10": "2026-11-12", "stage-1": "2026-11-16",
               "medalla-retirada": "2026-11-17"},
    "stats": {"sessions": 12, "silly": 3, "said": 17, "written": 8},
    "ui": {"flipped": {"great": 3}, "stageSeen": 1, "rot": 4, "lastNew": "words",
           "blocksSeen": [1]},
    "lastVisit": "2026-11-21",
    "lastExport": "2026-11-18",
}

NUEVOS_EN_STATS = ["reviews", "freeGames", "perfect", "streak", "bestStreak", "games"]
# La app apunta la visita de hoy al abrirse: ese campo SI puede cambiar, es su trabajo.
CAMBIAN_A_PROPOSITO = {"v", "lastVisit", "days"}
NUEVOS_EN_DIA = ["rev", "lapses", "free"]


def diferencias(viejo, nuevo, ruta=""):
    """Todo lo que había en el progreso viejo tiene que seguir igual en el nuevo."""
    fallos = []
    if isinstance(viejo, dict):
        if not isinstance(nuevo, dict):
            return ["%s: ya no es un objeto" % ruta]
        for k, v in viejo.items():
            if k not in nuevo:
                fallos.append("%s.%s: ha desaparecido" % (ruta, k))
            else:
                fallos += diferencias(v, nuevo[k], "%s.%s" % (ruta, k))
    elif isinstance(viejo, list):
        if not isinstance(nuevo, list) or len(nuevo) != len(viejo):
            return ["%s: la lista ha cambiado de tamano" % ruta]
        for i, v in enumerate(viejo):
            fallos += diferencias(v, nuevo[i], "%s[%d]" % (ruta, i))
    elif viejo != nuevo:
        fallos.append("%s: %r -> %r" % (ruta, viejo, nuevo))
    return fallos


def comparar(viejo, nuevo):
    """Todo lo de antes sigue igual. Los dias se comparan por fecha: pueden anadirse nuevos,
    pero ninguno de los de antes puede desaparecer ni cambiar."""
    fallos = diferencias({k: v for k, v in viejo.items() if k not in CAMBIAN_A_PROPOSITO}, nuevo)
    for d in viejo["days"]:
        igual = next((x for x in nuevo["days"] if x["date"] == d["date"]), None)
        if igual is None:
            fallos.append("days[%s]: ha desaparecido" % d["date"])
        else:
            fallos += diferencias(d, igual, "days[%s]" % d["date"])
    return fallos


def prueba_tandas(navegador, url):
    """Lo nuevo del dia tiene que alcanzarse sin salir ni acertar la secuencia buena."""
    print("Llegar a todo lo nuevo del dia")
    ctx = navegador.new_context(reduced_motion="reduce")
    page = ctx.new_page()
    errores = []
    page.on("pageerror", lambda e: errores.append(str(e)))
    entrar(page, url)

    boton = page.inner_text(".big-row .play-big").replace(chr(10), " ")
    check("lo nuevo" in boton.lower(), "el boton grande dice lo que da: %r" % boton[:60])
    promete = page.inner_text(".play-big .pb-sub")
    page.click(".big-row [data-go='play']")

    SEL = (".stage .btn.next, .stage #seguir, .stage .tile:not(.done), .stage .piece, "
           ".stage .mcard:not(.done), .stage #drum, .stage .chip, .stage .dot, .stage #ok, .stage #go")
    puentes = 0
    for _ in range(2000):
        if page.locator(".finish:not(.bridge):not(.crown)").count():
            break
        if page.locator(".bridge").count() and not page.locator(".bridge.visto").count():
            puentes += 1
            page.evaluate("() => document.querySelector('.bridge').classList.add('visto')")
            check(page.locator(".bridge #seguir").count() == 1 and page.locator(".bridge #parar").count() == 1,
                  "el puente %d ofrece seguir y parar" % puentes)
        loc = page.locator(SEL)
        n = loc.count()
        if not n:
            page.wait_for_timeout(250)
            continue
        try:
            loc.nth(random.randrange(n)).click(timeout=1200)
        except Exception:
            pass
        page.wait_for_timeout(70)

    check(puentes >= 1, "aparece el puente entre tandas (%d)" % puentes)
    fin = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress'))")
    check(len(fin["words"]) == TOPE_PALABRAS,
          "se llega a las %d palabras nuevas del dia (%d)" % (TOPE_PALABRAS, len(fin["words"])))
    check(len(fin["sentences"]) >= 1, "y a la frase nueva (%d)" % len(fin["sentences"]))
    check("%d palabras" % TOPE_PALABRAS in promete, "el panel prometia %r y se ha cumplido" % promete)

    page.goto(url + "#home")
    page.reload()
    page.wait_for_selector(".play-big", timeout=25000)
    ahora = page.inner_text(".big-row .play-big").replace(chr(10), " ")
    check("epasar" in ahora, "cuando ya no queda nada nuevo, el boton cambia: %r" % ahora[:60])
    check(not errores, "sin errores de JavaScript: %s" % errores[:2])
    ctx.close()
    print("")


def prueba_gym(navegador, url):
    """El rocodromo: entrenar sin limite con lo que ya sabe."""
    print("El rocodromo")
    ctx = navegador.new_context()
    # Se siembra antes de que arranque la app, para que ningun guardado anterior lo pise.
    ctx.add_init_script(SEMBRAR_PALABRAS)
    page = ctx.new_page()
    errores = []
    page.on("pageerror", lambda e: errores.append(str(e)))

    page.goto(url)
    page.wait_for_selector(".play-big", timeout=25000)
    botones = page.locator(".big-row .play-big").count()
    check(botones == 2, "el panel abre con DOS botones grandes: aprender y entrenar (%d)" % botones)
    check(page.locator(".big-row [data-go='gym']").count() == 1,
          "el del rocodromo esta al lado del de aprender, no escondido en un rincon")

    antes = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress')).stats")
    page.click(".big-row [data-go='gym']")
    page.wait_for_selector(".gym-pick", timeout=25000)
    check(True, "el rocodromo abre con el selector de juego")
    check(page.locator(".gym-pick .surprise").count() == 1, "Sorpresa es la opcion grande por defecto")
    tarjetas = page.locator(".gym-pick .game-card").count()
    check(tarjetas == 6, "y debajo estan los 6 minijuegos para elegir (%d)" % tarjetas)

    # Elegir un juego concreto: el de emparejar
    page.click(".gym-pick .game-card[data-arg='match']")
    page.wait_for_selector(".game-match .tile", timeout=25000)
    check(page.evaluate("() => location.hash") == "#gym/match", "elegir un juego lleva a ese juego")
    page.wait_for_selector(".stage .tile, .stage .piece, .stage .mcard, .stage #drum, .stage .chip",
                           timeout=25000)

    # Jugar "a lo loco": se pulsa un elemento al azar de los que haya, hasta cerrar una
    # partida. Al azar y no siempre el primero, porque en el de emparejar hay que alternar.
    SELECTOR = (".stage .tile:not(.done), .stage .piece, .stage .mcard:not(.done), "
                ".stage #drum, .stage .chip, .stage .dot, .stage #ok, .stage .btn")
    for _ in range(200):
        objetivo = page.locator(SELECTOR)
        n = objetivo.count()
        if not n:
            page.wait_for_timeout(300)
            continue
        try:
            objetivo.nth(random.randrange(n)).click(timeout=1500)
        except Exception:
            pass
        page.wait_for_timeout(150)
        hechas = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress')).stats.freeGames")
        if hechas > antes["freeGames"]:
            break
    page.wait_for_timeout(1500)

    despues = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress')).stats")
    check(despues["freeGames"] > antes["freeGames"],
          "las partidas del rocodromo se apuntan (%d -> %d)" % (antes["freeGames"], despues["freeGames"]))
    check(len(despues["games"]) >= 1, "queda registrado que minijuego se ha probado")
    check(despues["reviews"] >= antes["reviews"], "entrenar cuenta como repaso de verdad")
    dia = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress')).days.at(-1)")
    check(bool(dia) and dia.get("free", 0) >= 1, "y se apunta en el diario del dia: %s" % (dia or "sin dia"))
    palabras = page.evaluate("() => Object.keys(JSON.parse(localStorage.getItem('climbenglish:progress')).words).length")
    check(palabras == 10, "entrenar NO da palabras nuevas: siguen siendo %d" % palabras)
    check(page.evaluate("() => location.hash") == "#gym/match", "sigue en el juego elegido, no la echa fuera")
    check(list(despues["games"]) == ["match"], "y solo ha jugado al que eligio: %s" % list(despues["games"]))

    page.goto(url + "#progress")
    page.reload()
    page.wait_for_selector(".progress", timeout=25000)
    check(page.locator(".gym-panel").count() == 1, "el rocodromo tiene su propio panel en Mi progreso")
    check(not errores, "sin errores de JavaScript en el rocodromo: %s" % errores[:2])
    ctx.close()
    print("")


def prueba_lagartija(navegador, url):
    """La lagartija del mapa: se desplaza por el tramo segun lo que lleva del bloque."""
    print("La lagartija del mapa")
    # El guion de siembra corre en CADA navegacion, asi que recargar borraba lo que el
    # test iba aprendiendo. Aqui se siembra solo la primera vez, como en la tablet.
    semilla = SEMBRAR_PALABRAS.replace("(() => {", "(() => { if (localStorage.getItem('climbenglish:progress')) return;", 1)
    ctx = navegador.new_context()
    ctx.add_init_script(semilla)        # 10 palabras del bloque 1, que tiene 16
    page = ctx.new_page()
    errores = []
    page.on("pageerror", lambda e: errores.append(str(e)))

    leer = lambda: page.evaluate(
        "() => JSON.parse(localStorage.getItem('climbenglish:progress')).stats.geckoAt")
    # Donde esta pintada de verdad. El atributo salta al instante; lo que se desliza es esto.
    donde = lambda: page.evaluate(
        "() => getComputedStyle(document.querySelector('#gecko')).transform")
    meta = lambda: page.evaluate("() => document.querySelector('#gecko').dataset.to")
    anda = lambda: page.evaluate(
        "() => document.querySelector('#gecko').classList.contains('walking')")

    def aprende(ids, dia):
        """Mete palabras como si las hubiera aprendido otro dia, y recarga."""
        guion = ("(() => { const K = 'climbenglish:progress';"
                 " const p = JSON.parse(localStorage.getItem(K) || 'null'); if (!p) return;"
                 " for (const id of " + json.dumps(ids) + ")"
                 "   p.words[id] = { box: 1, learned: " + json.dumps(dia) + ","
                 "     due: " + json.dumps(dia) + ", last: " + json.dumps(dia) + ","
                 "     ok: 1, seen: 1, said: 0, written: 0 };"
                 " localStorage.setItem(K, JSON.stringify(p)); })();")
        ctx.add_init_script(guion)
        page.reload()
        page.wait_for_selector(".route #gecko", timeout=25000)

    def xy(v):
        """Saca los dos numeros de un matrix(...) o de un translate(...px, ...px)."""
        n = [float(x) for x in re.findall(r"-?\d+\.?\d*", v)]
        return (round(n[-2], 1), round(n[-1], 1))

    def hasta_quieta(limite=60):
        """Sigue la lagartija hasta que para. Devuelve las posiciones por las que pasa."""
        vistas, quieta = [], 0
        for _ in range(limite):
            v = donde()
            if not vistas or vistas[-1] != v:
                vistas.append(v)
                quieta = 0
            else:
                quieta += 1
                if len(vistas) > 1 and quieta >= 3:
                    break
            page.wait_for_timeout(100)
        return vistas

    page.goto(url + "#progress")
    page.wait_for_selector(".route #gecko", timeout=25000)
    check(page.locator(".route #gecko").count() == 1, "hay una sola lagartija, y va en el sendero")
    check(page.locator(".hold .gecko").count() == 0, "ya no cuelga del agarre")
    check(page.locator(".route #climbed").count() == 1, "y detras lleva el sendero ya subido")

    # El progreso sembrado no traia geckoAt: sale de abajo y tiene tramo que recorrer.
    paso = hasta_quieta()
    check(anda(), "arranca con camino que hacer, no pegada a su sitio")
    check(len(paso) >= 3,
          "y se DESLIZA: pasa por %d posiciones, no da un salto seco" % len(paso))
    check(xy(paso[-1]) == xy(meta()),
          "hasta plantarse donde le toca: %s (meta %s)" % (xy(paso[-1]), xy(meta())))

    uno = leer()
    check(0 < uno < 1, "queda a medio tramo, no pegada al agarre: %.3f" % uno)
    check(abs(uno - 10 / 16) < 0.01,
          "y a la altura que le toca: 10 de 16 palabras del bloque = %.3f" % uno)

    # Volver a abrir el mismo dia, sin aprender nada: se queda quieta donde estaba.
    page.goto(url + "#home")
    page.goto(url + "#progress")
    page.wait_for_selector(".route #gecko", timeout=25000)
    check(not anda(), "al volver sin aprender nada se queda quieta, sin salto raro")
    check(abs(leer() - uno) < 0.001, "y no se mueve sola: %.3f" % leer())

    # Otro dia, tres palabras nuevas: tiene que volver a moverse, y un trozo que se vea.
    aprende(["w-good", "w-my", "w-friend"], "2026-11-03")
    check(anda(), "con tres palabras mas vuelve a tener camino que hacer")
    paso2 = hasta_quieta()
    check(len(paso2) >= 3, "y se vuelve a deslizar (%d posiciones)" % len(paso2))
    dos = leer()
    check(dos > uno, "sube: %.3f -> %.3f" % (uno, dos))
    check(abs(dos - 13 / 16) < 0.01, "13 de 16 palabras del bloque = %.3f" % dos)

    # Cerrar el bloque la deja justo en el agarre siguiente, no a medias.
    aprende(["w-thank-you", "w-morning", "w-night"], "2026-11-04")
    hasta_quieta()
    cerrado = leer()
    check(abs(cerrado - 1) < 0.001, "al cerrar el bloque llega justo al agarre 2: %.3f" % cerrado)
    check(page.locator(".hold.done").count() >= 1, "y el agarre queda marcado como hecho")

    check(not errores, "sin errores de JavaScript en el mapa: %s" % errores[:2])
    ctx.close()
    print("")


def prueba_voz(navegador, url):
    """La voz solo dice ingles: ni español ni grafias, pase lo que pase."""
    print("La voz solo dice ingles")
    ctx = navegador.new_context()
    ctx.add_init_script(SEMBRAR_PALABRAS)
    ctx.add_init_script("""(() => {
      window.__dicho = [];
      const voz = { name: 'Prueba GB', lang: 'en-GB', default: true, localService: true, voiceURI: 'p' };
      Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: {
        getVoices: () => [voz],
        speak(u) { window.__dicho.push(u.text); setTimeout(() => u.onend && u.onend(), 5); },
        cancel() {}, pause() {}, resume() {},
        speaking: false, pending: false, paused: false,
        onvoiceschanged: null, addEventListener() {}, removeEventListener() {},
      } });
      Object.defineProperty(window, 'SpeechSynthesisUtterance', { configurable: true,
        value: function (t) { this.text = t; } });
    })();""")
    page = ctx.new_page()
    errores, dichos = [], []
    page.on("pageerror", lambda e: errores.append(str(e)))
    page.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)

    page.goto(url + "#grammar")
    page.wait_for_selector(".rule-list .rule-card", timeout=25000)

    # El filtro, probado directamente con los casos reales que se colaban.
    veredicto = page.evaluate("""async () => {
      const m = await import('./js/core/speech.js');
      const casos = {
        'water': true, 'Good night!': true, 'I am not tired.': true, "don't": true,
        'climber': true, 'dogs': true, 'T-shirt': true,
        'No, calla': false, 'uóte': false, 'cláim': false, 'síses': false,
        'Dos: la g y la h': false, 'romper el ayuno': false, 'Al principio: MÁUN-tin': false,
      };
      const mal = [];
      for (const [t, esperado] of Object.entries(casos))
        if (m.isEnglish(t) !== esperado) mal.push(t + ' -> ' + m.isEnglish(t));
      return mal;
    }""")
    check(not veredicto, "el filtro acierta en los 14 casos reales: %s" % (veredicto or "todos"))

    # Y ahora de verdad: jugar trucos enteros y mirar QUE sale por el altavoz.
    barrido = page.evaluate("""async () => {
      const m = await import('./js/core/speech.js');
      const { content } = await import('./js/core/content.js');
      const mal = [];
      for (const g of content.grammar) {
        for (const sc of g.scenes || [])
          if (!m.isEnglish(sc.en)) mal.push(g.id + ' escena: ' + sc.en);
        for (const q of g.play || []) {
          const t = q.en ? q.en.replace('___', q.answer) : q.say;
          if (!t) mal.push(g.id + ' juego sin say');
          else if (!m.isEnglish(t)) mal.push(g.id + ' juego: ' + t);
        }
      }
      for (const w of content.words)
        if (w.say && !m.isEnglish(w.say)) mal.push('palabra ' + w.id + ': ' + w.say);
      return { mal, fichas: content.grammar.length };
    }""")
    check(not barrido["mal"], "las %d fichas enteras solo mandan ingles a la voz: %s"
          % (barrido["fichas"], barrido["mal"][:3] or "ninguna se sale"))

    abiertas = page.locator(".rule-list .rule-card:not(.locked)")
    check(abiertas.count() > 0, "hay fichas abiertas para jugar (%d)" % abiertas.count())

    # Y ahora de verdad: jugar una ficha entera y mirar QUE sale por el altavoz. Una sola y
    # sin navegar en medio: recargar entre fichas vaciaba el registro y hacia la prueba
    # inestable, y para comprobar que lo que suena es ingles basta con una.
    abiertas.first.click(timeout=5000, force=True)
    page.wait_for_selector(".stage .idea", timeout=15000)
    for _ in range(80):
        if page.locator(".finish").count():
            break
        sig = page.locator(".stage .btn.next")
        opts = page.locator(".options .opt:not([disabled]):not(.done)")
        if sig.count():
            try:
                sig.first.click(timeout=1500, force=True)
            except Exception:
                pass
        elif opts.count():
            try:
                opts.first.click(timeout=1500, force=True)
            except Exception:
                pass
        else:
            break
        page.wait_for_timeout(150)
    dichos = page.evaluate("() => window.__dicho || []")


    check(len(dichos) > 0, "la voz ha hablado durante las fichas (%d veces)" % len(dichos))
    sucios = page.evaluate("""async (textos) => {
      const m = await import('./js/core/speech.js');
      return textos.filter(t => !m.isEnglish(t));
    }""", dichos)
    check(not sucios, "y todo lo que ha dicho es ingles. No ingles: %s" % (sucios or "nada"))
    check(not errores, "sin errores ni quejas de la voz en consola: %s" % errores[:2])

    # El buscador de Mayores: oir CUALQUIER palabra del banco sin desbloquearla.
    antes = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress'))")
    page.goto(url + "#settings")
    page.wait_for_selector("#wsearch", timeout=25000)
    parejas = page.locator(".pairs .pair").count()
    check(parejas == 3, "estan las 3 parejas que la grafia escribe igual (%d)" % parejas)

    page.evaluate("() => { window.__dicho.length = 0; }")
    page.click(".pairs .pair")                     # a / are
    page.wait_for_timeout(1600)
    pareja = page.evaluate("() => window.__dicho")
    check(pareja == ["a", "are"], "la pareja suena seguida y en orden: %s" % pareja)

    page.fill("#wsearch", "arm")
    page.wait_for_timeout(200)
    filas = page.locator(".wlist .wrow").count()
    check(filas >= 1, "el buscador encuentra la palabra (%d filas)" % filas)
    bloqueada = page.evaluate("""() => {
      const p = JSON.parse(localStorage.getItem('climbenglish:progress'));
      return !p.words['w-arm'];
    }""")
    check(bloqueada, "y «arm» NO esta desbloqueada: se puede oir igual")
    page.evaluate("() => { window.__dicho.length = 0; }")
    page.click(".wlist .wrow .say")
    page.wait_for_timeout(600)
    check(page.evaluate("() => window.__dicho") == ["arm"], "la dice al tocar el altavoz")

    page.fill("#wsearch", "mano")
    page.wait_for_timeout(200)
    check(page.locator(".wlist .wrow").count() >= 1, "tambien busca por el significado en español")

    despues = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress'))")
    check(despues["words"] == antes["words"] and despues["stats"] == antes["stats"],
          "y escuchar desde Mayores NO toca el progreso de la alumna")
    check(not errores, "sin errores de JavaScript en Mayores: %s" % errores[:2])
    ctx.close()
    print("")


def prueba_reto(navegador, url):
    """El reto de saltarse un bloque que ya se sabe."""
    print("El reto del bloque")
    # Bloque 1 entero aprendido: el reto que toca es el del bloque 2, sin empezar.
    semilla = """(() => {
      if (localStorage.getItem('climbenglish:progress')) return;
      const w = {};
      for (const id of %s) w[id] = { box: 3, learned: '2026-11-01', due: '2026-12-30',
        last: '2026-11-02', ok: 5, seen: 5, said: 0, written: 0 };
      localStorage.setItem('climbenglish:progress', JSON.stringify({
        v: 2, created: '2026-11-01',
        settings: { name: 'Alumna', dark: true, mic: false, voice: 'en-GB', rate: 0.85, forceVoice: false },
        words: w, sentences: {}, grammar: {}, songs: {}, days: [], medals: {}, retos: {},
        stats: { sessions: 6, silly: 0, said: 0, written: 0, reviews: 0, freeGames: 0,
                 perfect: 0, streak: 0, bestStreak: 0, games: {}, geckoAt: 0 },
        ui: { flipped: {}, stageSeen: 0, rot: 0, lastNew: 'words', blocksSeen: [] },
        lastVisit: '2026-11-02', lastExport: null,
      }));
    })();""" % json.dumps(BLOQUE1)

    def abre(acierta):
        """Juega el reto del bloque 2 acertando (o no) y devuelve el progreso final."""
        ctx = navegador.new_context()
        ctx.add_init_script(semilla)
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        page.wait_for_selector(".play-big", timeout=25000)
        return ctx, page, errs

    # 1. Se ofrece solo, en el panel.
    ctx, page, errs = abre(True)
    check(page.locator(".reto-offer").count() == 1, "el reto se ofrece solo en el panel")
    titulo = page.evaluate("""async () => {
      const { content } = await import('./js/core/content.js');
      return content.blocks.find(b => b.n === 2).title.es;
    }""")
    check(titulo.lower() in page.locator(".reto-offer").inner_text().lower(),
          "y la oferta nombra el bloque: %s" % titulo)

    # 2. Acertando todo: las palabras pasan a sabidas y el bloque se corona.
    page.click(".reto-offer")
    page.wait_for_selector(".reto", timeout=25000)
    check(page.locator("#vamos").count() == 1, "explica de qué va antes de empezar")
    page.click("#vamos")
    page.wait_for_selector(".options .opt", timeout=25000)
    buenas = page.evaluate("""async () => {
      const { content, blockWords } = await import('./js/core/content.js');
      return Object.fromEntries(blockWords(2).map(w => [w.es, w.id]));
    }""")
    for _ in range(40):
        if page.locator(".finish").count():
            break
        pista = page.locator(".prompt .pic-es").inner_text()
        objetivo = buenas.get(pista)
        try:
            page.click(".options .opt[data-id='%s']" % objetivo, timeout=2500, force=True)
        except Exception:
            break
        page.wait_for_timeout(180)
    page.wait_for_selector(".finish", timeout=15000)
    p = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress'))")
    b2 = page.evaluate("""async () => {
      const { blockWords } = await import('./js/core/content.js');
      return blockWords(2).map(w => w.id);
    }""")
    sabidas = [i for i in b2 if p["words"].get(i)]
    check(len(sabidas) == len(b2), "acertando todas, el bloque entero pasa a sabido (%d de %d)"
          % (len(sabidas), len(b2)))
    cajas = {p["words"][i]["box"] for i in sabidas}
    check(cajas == {1}, "y entran en la CAJA 1, no dominadas: %s" % cajas)
    check(p["retos"].get("2", {}).get("r") == "pasado", "queda apuntado que lo paso")
    check(not errs, "sin errores de JavaScript en el reto: %s" % errs[:2])
    page.goto(url)
    page.wait_for_selector(".play-big", timeout=25000)
    ofrece = page.locator(".reto-offer")
    check(not ofrece.count() or ofrece.get_attribute("data-arg") != "2",
          "el reto del 2 no se vuelve a ofrecer (ahora ofrece: %s)"
          % (ofrece.get_attribute("data-arg") if ofrece.count() else "ninguno"))
    dia = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress')).days.at(-1)")
    check(dia.get("newWords", 0) == 0 and dia.get("retoWords", 0) == 16,
          "las saltadas NO gastan el cupo diario: newWords=%s retoWords=%s"
          % (dia.get("newWords"), dia.get("retoWords")))
    nuevo_hoy = page.evaluate("""async () => {
      const { leftToday } = await import('./js/core/path.js');
      return leftToday().words;
    }""")
    check(nuevo_hoy > 0, "y le siguen quedando palabras nuevas hoy (%d)" % nuevo_hoy)
    ctx.close()

    # 3. Fallando: no se marca NADA y lo aprende como siempre.
    ctx, page, errs = abre(False)
    page.click(".reto-offer")
    page.wait_for_selector(".reto", timeout=25000)
    page.click("#vamos")
    page.wait_for_selector(".options .opt", timeout=25000)
    for _ in range(40):
        if page.locator(".finish").count():
            break
        try:                       # siempre la primera opcion: fallara casi todas
            page.locator(".options .opt").first.click(timeout=2500, force=True)
        except Exception:
            break
        page.wait_for_timeout(180)
    page.wait_for_selector(".finish", timeout=15000)
    p = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress'))")
    sabidas = [i for i in b2 if p["words"].get(i)]
    check(not sabidas, "por debajo del 80%% no se marca NINGUNA palabra (%d)" % len(sabidas))
    check(p["retos"].get("2", {}).get("r") == "no", "queda apuntado el intento")
    texto = page.locator(".finish").inner_text().lower()
    feo = [x for x in ("suspend", "mal", "fallo", "fallaste", "error", "incorrect") if x in texto]
    check(not feo, "y el final no se lee como un suspenso: %s" % (feo or texto[:50]))
    check(not errs, "sin errores de JavaScript al no superarlo: %s" % errs[:2])
    ctx.close()
    print("")


def prueba_juegos(navegador, url):
    """Los juegos crecen con lo que sabe, SIN que la sesion se alargue."""
    print("Los juegos crecen")
    ctx = navegador.new_context()
    ctx.add_init_script(SEMBRAR_PALABRAS)      # hace falta un nombre, o sale la bienvenida
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_selector(".play-big", timeout=25000)

    # Se mide el tamaño real de la sesion a cada nivel de vocabulario, montando el
    # progreso EN MEMORIA (sin guardar): interesa el calculo, no el almacen.
    medida = page.evaluate("""async (tallas) => {
      const path = await import('./js/core/path.js');
      const ses = await import('./js/core/session.js');
      const { state } = await import('./js/core/store.js');
      const { content } = await import('./js/core/content.js');
      const out = [];
      for (const n of tallas) {
        state.words = {};
        for (const w of content.words.slice(0, n))
          state.words[w.id] = { box: 1, learned: '2026-01-01', due: '2026-01-01',
                                last: '2026-01-01', ok: 1, seen: 1, said: 0, written: 0 };
        const plan = ses.makePlan();
        const nivel = path.nivelJuego();
        // Lo que pide cada juego: misma cuenta que usan ellos por dentro.
        const piden = {
          match: path.tamanoJuego(4, 7),
          intruso: path.tamanoJuego(4, 7),
          memory: path.tamanoJuego(path.englishLevel() >= 30 ? 6 : 4, 7),
          golpes: 3 + Math.floor(nivel / 2),
        };
        const partidas = ses.juegosPorSesion();
        const medio = (piden.match + piden.intruso + piden.memory + piden.golpes) / 4;
        out.push({ n, nivel, partidas, pozo: plan.words.length, piden,
                   nuevas: plan.newWords.length, frase: !!plan.newSentence,
                   mayor: Math.max(...Object.values(piden)),
                   trabajo: Math.round(partidas * medio) });
      }
      state.words = {};
      return out;
    }""", [10, 50, 100, 200])

    for m in medida:
        print("      %3d palabras -> nivel %d | %d partidas | pozo %d | el mayor pide %d | trabajo %d"
              % (m["n"], m["nivel"], m["partidas"], m["pozo"], m["mayor"], m["trabajo"]))

    niveles = [m["nivel"] for m in medida]
    check(niveles == sorted(niveles) and niveles[0] < niveles[-1],
          "el nivel sube con lo que sabe: %s" % niveles)
    crecen = [m["piden"]["match"] for m in medida]
    check(crecen[-1] > crecen[0], "emparejar deja de ser siempre 4 parejas: %s" % crecen)

    # EL EFECTO CRUZADO 1: un juego que pide mas palabras de las que trae la sesion se
    # queda corto igual, y el crecimiento seria mentira.
    cortos = [m for m in medida if m["pozo"] < m["mayor"]]
    check(not cortos, "la sesion trae bastantes palabras para el juego mas grande: %s"
          % [(m["n"], m["pozo"], m["mayor"]) for m in cortos])

    # EL EFECTO CRUZADO 2: juegos mas grandes Y las mismas partidas alargarian la sesion.
    trabajos = [m["trabajo"] for m in medida]
    check(max(trabajos) <= min(trabajos) * 1.35,
          "la sesion no se dispara al crecer los juegos: %s" % trabajos)
    sin_nuevas = [m["n"] for m in medida if not m["nuevas"] and not m["frase"]]
    check(not sin_nuevas,
          "a ningun nivel se queda la sesion sin material nuevo: %s" % (sin_nuevas or "ninguno"))
    check(not errs, "sin errores de JavaScript: %s" % errs[:2])
    ctx.close()
    print("")


def prueba_punteria(navegador, url):
    """Que vea lo bien que lo hace, sin que parezca una nota ni la hunda un dia malo."""
    print("La punteria")
    # Diez dias de juego: nueve buenos y HOY malo, para comprobar que el dia malo no
    # tumba lo que ve.
    dias = []
    for i in range(1, 10):
        dias.append({"date": "2026-11-%02d" % (20 + i - 1), "newWords": 4, "newSentences": 1,
                     "wordSessions": 2, "sentenceSessions": 1, "minutes": 0, "grammar": 0,
                     "tricks": 0, "rev": [20, 19], "lapses": 0, "free": 0, "retoWords": 0})
    dias.append({"date": "2026-12-01", "newWords": 0, "newSentences": 0, "wordSessions": 0,
                 "sentenceSessions": 0, "minutes": 0, "grammar": 0, "tricks": 0,
                 "rev": [10, 2], "lapses": 6, "free": 0, "retoWords": 0})
    semilla = SEMBRAR_PALABRAS.replace("days: [],", "days: " + json.dumps(dias) + ",", 1)
    semilla = semilla.replace("bestStreak: 0", "bestStreak: 23", 1)
    semilla = semilla.replace("(() => {",
                              "(() => { if (localStorage.getItem('climbenglish:progress')) return;", 1)
    ctx = navegador.new_context()
    ctx.add_init_script(semilla)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))

    # --- Lo que ve la alumna ---
    page.goto(url + "#progress")
    page.wait_for_selector(".panel.aim", timeout=25000)
    aim = page.locator(".panel.aim").inner_text()
    check("173" in aim, "ve sus aciertos de siempre (9x19 + 2 = 173): %r" % plano(aim)[:70])
    check("23" in aim, "y su mejor racha")
    check("%" not in aim, "NO ve ningun porcentaje: %r" % plano(aim)[:70])
    feo = [x for x in ("mal", "fallo", "error", "suspen", "peor") if x in aim.lower()]
    check(not feo, "ni ninguna palabra de castigo: %s" % feo)

    # El dia malo de hoy no puede bajar el numero grande.
    antes = page.evaluate("""async () => {
      const { punteria } = await import('./js/core/path.js');
      return punteria().aciertos; }""")
    page.evaluate("""async () => {
      const { state, save, today } = await import('./js/core/store.js');
      const d = today(); d.rev = [d.rev[0] + 30, d.rev[1]]; d.lapses += 10; save();
    }""")
    despues = page.evaluate("""async () => {
      const { punteria } = await import('./js/core/path.js');
      return punteria().aciertos; }""")
    check(despues >= antes, "un dia malo NO le baja el numero grande: %d -> %d" % (antes, despues))

    # --- Lo que ve el adulto ---
    page.goto(url + "#settings")
    page.wait_for_selector(".settings", timeout=25000)
    paneles = page.locator(".panel").all_inner_texts()
    ritmo = [t for t in paneles if "viene bien el ritmo" in t.lower()]
    check(len(ritmo) == 1, "hay un panel de ritmo en Mayores (%d)" % len(ritmo))
    txt = ritmo[0] if ritmo else ""
    check("%" in txt, "con el porcentaje de verdad: %r" % plano(txt)[:90])
    check("caja" in txt.lower(), "y el reparto por cajas de repaso")
    # El atasco de fichas: saltarse bloques con el reto adelanta el vocabulario y NO los
    # trucos, que siguen a 1+2 al dia. Esto deja verlo sin tener la tablet delante.
    casos = page.evaluate("""async () => {
      const { state } = await import('./js/core/store.js');
      const { content, blockWords } = await import('./js/core/content.js');
      const { atascoFichas } = await import('./js/core/path.js');
      const monta = (hastaVocab, fichasLeidasHasta) => {
        state.words = {}; state.grammar = {};
        for (let n = 1; n <= hastaVocab; n++) for (const w of blockWords(n))
          state.words[w.id] = { box: 2, learned: '2026-11-01', due: '2026-12-20',
                                last: '2026-11-25', ok: 3, seen: 3, said: 0, written: 0 };
        for (const g of content.grammar.filter(g => g.block <= fichasLeidasHasta))
          state.grammar[g.id] = { seen: '2026-11-25', plays: 1 };
        return atascoFichas();
      };
      const r = { aldia: monta(3, 3), empieza: monta(5, 3), atasco: monta(7, 2) };
      state.words = {}; state.grammar = {};
      return r;
    }""")
    for k, v in casos.items():
        print("      %-8s vocab bloque %d, fichas del %s -> distancia %d, pendientes %d"
              % (k, v["vocab"], v["truco"] or v["regla"], v["distancia"], v["pendientes"]))
    check(casos["aldia"]["distancia"] <= 1, "al dia: distancia %d" % casos["aldia"]["distancia"])
    check(2 <= casos["empieza"]["distancia"] < 4,
          "empezando a atascarse: distancia %d" % casos["empieza"]["distancia"])
    check(casos["atasco"]["distancia"] >= 4,
          "atasco real: distancia %d" % casos["atasco"]["distancia"])

    page.goto(url + "#settings")
    page.wait_for_selector(".settings", timeout=25000)
    ritmo = [t for t in page.locator(".panel").all_inner_texts() if "viene bien el ritmo" in t.lower()]
    check(ritmo and "fichas del" in ritmo[0], "Mayores dice en que bloque van las fichas")
    check(ritmo and "Pendientes" in ritmo[0], "y cuantas quedan pendientes")

    check(not errs, "sin errores de JavaScript: %s" % errs[:2])
    ctx.close()
    print("")


def prueba_intruso(navegador, url):
    """El intruso: el modo nuevo de oir una FRASE y elegir su dibujo."""
    print("El intruso con frases")
    ctx = navegador.new_context()
    ctx.add_init_script(SEMBRAR_PALABRAS.replace(
        "(() => {", "(() => { if (localStorage.getItem('climbenglish:progress')) return;", 1))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_selector(".play-big", timeout=25000)

    # Se montan cuatro frases descubiertas con emoji distinto y se mira el reparto de modos.
    r = page.evaluate("""async () => {
      const { state, save } = await import('./js/core/store.js');
      const { content } = await import('./js/core/content.js');
      const vistos = new Set();
      const frases = content.sentences.filter(s =>
        s.emoji && !vistos.has(s.emoji) && vistos.add(s.emoji)).slice(0, 4);
      for (const s of frases)
        state.sentences[s.id] = { box: 2, learned: '2026-11-01', due: '2026-12-30',
                                  last: '2026-11-02', ok: 3, seen: 4 };
      save();
      return { frases: frases.map(s => ({ id: s.id, emoji: s.emoji, en: s.en })) };
    }""")
    check(len(r["frases"]) >= 3, "hay frases descubiertas con emoji distinto (%d)" % len(r["frases"]))

    page.goto(url + "#gym/intruder")
    page.reload()
    page.wait_for_selector(".options .opt", timeout=25000)

    # El modo se reconoce por el texto de instrucciones, que es distinto en cada uno.
    # Contar clics no vale: cuando se falla, la misma ronda se vuelve a pintar.
    MODOS = {"caza la palabra": "palabra", "escucha y caza el dibujo": "oir palabra",
             "escucha la frase": "frase"}
    rondas, ultimo = [], None
    for _ in range(30):
        if not page.locator(".options .opt").count():
            break
        guia = plano(page.locator(".howto").first.inner_text()).lower()
        modo = next((v for k, v in MODOS.items() if k in guia), "?")
        emojis = page.evaluate(
            "() => [...document.querySelectorAll('.options .opt .pic-emoji')].map(e => e.textContent)")
        firma = (modo, tuple(emojis))
        if firma != ultimo:
            rondas.append(modo)
            ultimo = firma
            if emojis:
                check(len(set(emojis)) == len(emojis),
                      "ronda de %s sin emojis repetidos: %s" % (modo, emojis))
        try:
            page.locator(".options .opt:not([disabled]):not(.done)").first.click(timeout=2500, force=True)
        except Exception:
            break
        page.wait_for_timeout(240)

    print("      modos jugados: %s" % " / ".join(rondas))
    check("palabra" in rondas, "hay rondas de elegir la palabra")
    check("oir palabra" in rondas, "hay rondas de oir la palabra y elegir el dibujo")
    check("frase" in rondas, "hay rondas de OIR LA FRASE y elegir su dibujo (modo nuevo)")
    check(rondas[:3] == ["palabra", "oir palabra", "frase"],
          "y se turnan por orden: %s" % rondas[:3])
    # En el modo de frase las opciones son solo el emoji: el español delataria la respuesta.
    check(page.evaluate("() => !document.querySelector('.options.pics .pic-es')"),
          "las opciones de frase no llevan el español debajo")
    check(not errs, "sin errores de JavaScript en el intruso: %s" % errs[:2])
    ctx.close()
    print("")


def prueba_migracion(navegador, url):
    """Actualiza una tablet con progreso del esquema 1 y comprueba que no se pierde nada."""
    print("Actualizacion de una tablet con progreso guardado (esquema 1 -> 2)")
    ctx = navegador.new_context()
    page = ctx.new_page()
    errores = []
    page.on("pageerror", lambda e: errores.append(str(e)))

    page.goto(url + "__seed.html")
    page.evaluate("p => localStorage.setItem('climbenglish:progress', JSON.stringify(p))", PROGRESO_V1)
    antes_texto = page.evaluate("() => localStorage.getItem('climbenglish:progress')")

    page.goto(url)                      # aqui se actualiza sola
    page.wait_for_selector(".play-big", timeout=25000)
    nuevo = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress'))")

    check(nuevo["v"] == SCHEMA, "el progreso queda en el esquema %d" % SCHEMA)
    difs = comparar(PROGRESO_V1, nuevo)
    check(not difs, "no se pierde ni cambia nada de lo anterior%s" % ("" if not difs else ": " + "; ".join(difs[:4])))

    check(all(k in nuevo["stats"] for k in NUEVOS_EN_STATS), "aparecen los contadores nuevos de stats")
    check(all(nuevo["stats"][k] == 0 for k in NUEVOS_EN_STATS if k != "games"),
          "los contadores nuevos empiezan en cero, no dan error")
    check(all(all(k in d for k in NUEVOS_EN_DIA) for d in nuevo["days"]),
          "los dias antiguos reciben los contadores nuevos")
    check(all(d["rev"] == [0, 0] and d["lapses"] == 0 for d in nuevo["days"]),
          "y empiezan a contar hoy, sin inventarse datos de los dias pasados")

    check(sorted(nuevo["medals"]) == sorted(PROGRESO_V1["medals"]), "estan TODAS las medallas conseguidas")
    check(nuevo["medals"].get("medalla-retirada") == "2026-11-17",
          "una medalla que ya no esta en el catalogo tampoco se pierde")
    page.goto(url + "#progress")
    page.wait_for_selector(".medals", timeout=20000)
    ganadas = page.locator(".medal.got").count()
    check(ganadas >= 4, "las 4 medallas se siguen viendo en Mi progreso (%d)" % ganadas)

    copias = page.evaluate("() => Object.keys(localStorage).filter(k => k.startsWith('climbenglish:backup'))")
    check("climbenglish:backup" in copias, "se ha guardado una copia de seguridad")
    copia = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:backup'))")
    check(copia["texto"] == antes_texto, "la copia es exactamente el progreso de antes de actualizar")
    check("formato 1" in copia["motivo"], "y dice por que se hizo: %r" % copia["motivo"])

    page.goto(url + "#settings")
    page.wait_for_selector(".settings", timeout=20000)
    check(page.locator("[data-restore]").count() >= 1, "la copia se puede recuperar desde Mayores")

    # Volver a abrir no vuelve a migrar ni pierde nada.
    page.goto(url)
    page.wait_for_selector(".play-big", timeout=25000)
    otra = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress'))")
    check(not comparar(PROGRESO_V1, otra), "al abrirla de nuevo sigue todo en su sitio")
    check(not errores, "sin errores de JavaScript durante la actualizacion: %s" % errores[:2])
    ctx.close()
    print("")


def main():
    wd = threading.Timer(360, _watchdog)
    wd.daemon = True
    wd.start()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d%s" % (srv.server_address[1], BASE)
    print("Sirviendo %s en %s\n" % (ROOT.name, url))

    with sync_playwright() as pw:
        navegador = pw.chromium.launch()

        solo = None
        for a in sys.argv[1:]:
            if a.startswith('--solo='):
                solo = a.split('=', 1)[1]
        if solo:
            sueltas = {'tandas': prueba_tandas, 'gym': prueba_gym,
                       'lagartija': prueba_lagartija, 'migracion': prueba_migracion,
                       'voz': prueba_voz, 'reto': prueba_reto, 'juegos': prueba_juegos, 'punteria': prueba_punteria, 'intruso': prueba_intruso}
            if solo not in sueltas:
                print('--solo admite: %s' % ', '.join(sorted(sueltas)))
                return 2
            sueltas[solo](navegador, url)
            navegador.close()
            srv.shutdown()
            wd.cancel()
            print('%d fallos.' % len(fallos) if fallos else 'Todo correcto.')
            return 1 if fallos else 0

        ctx = navegador.new_context(accept_downloads=True)
        page = ctx.new_page()
        errores = []
        page.on("pageerror", lambda e: errores.append(str(e)))
        # Los fallos de red son de la prueba sin conexion, no de la app.
        de_red = lambda t: "ERR_" in t or "Failed to load resource" in t
        page.on("console", lambda m: errores.append(m.text) if m.type == "error" and not de_red(m.text) else None)

        prueba_migracion(navegador, url)

        print("Convivencia con otra app del mismo origen")
        page.goto(url + "__seed.html")
        page.evaluate(SEMBRAR)
        page.goto(url)
        sw_listo(page)
        page.wait_for_timeout(800)
        check(OTRA_CACHE in caches_de(page), "la cache de la otra app sigue ahi tras activarse el service worker")
        check(OTRA_CLAVE in claves(page), "los datos de la otra app siguen en localStorage")
        propias = [k for k in caches_de(page) if k.startswith("climbenglish-")]
        check(len(propias) == 1, "la app tiene una sola cache propia: %s" % propias)

        print("\nPrefijo propio en las claves")
        page.wait_for_selector("#who", timeout=20000)
        page.fill("#who", "Alumna")
        page.click("#start")
        page.wait_for_selector("#go")
        page.click("#go")
        page.wait_for_selector(".play-big", timeout=20000)
        nuestras = [k for k in claves(page) if not k.startswith("deutschb2:")]
        check(all(k.startswith("climbenglish:") for k in nuestras) and "climbenglish:progress" in nuestras,
              "todas sus claves llevan su prefijo: %s" % nuestras)
        guardado = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress'))")
        check(guardado.get("v") == SCHEMA, "el progreso lleva version de esquema v=%s" % guardado.get("v"))
        check(guardado["settings"]["name"] == "Alumna", "el nombre se ha guardado")

        print("\nCopia de seguridad")
        page.goto(url + "#settings")
        page.wait_for_selector("#export")
        with page.expect_download() as dl:
            page.click("#export")
        fichero = json.loads(pathlib.Path(dl.value.path()).read_text(encoding="utf-8"))
        check(fichero.get("app") == "climbenglish", "el archivo dice de que app es: %r" % fichero.get("app"))
        check(fichero.get("schema") == SCHEMA, "el archivo dice la version de formato: %r" % fichero.get("schema"))
        check(fichero.get("progress", {}).get("settings", {}).get("name") == "Alumna", "el archivo lleva el progreso")
        check(dl.value.suggested_filename.startswith("climbenglish-"),
              "nombre de archivo: %s" % dl.value.suggested_filename)

        with tempfile.TemporaryDirectory() as tmp:
            ajeno = pathlib.Path(tmp) / "deutschb2-copia.json"
            ajeno.write_text(json.dumps({"app": "deutschb2", "schema": 1, "progress": {"v": 1, "items": {}}}),
                             encoding="utf-8")
            page.set_input_files("#import", str(ajeno))
            page.wait_for_selector("#confirm .note")
            msg = page.inner_text("#confirm")
            check("deutschb2" in msg and "otra app" in msg, "rechaza el archivo de Deutsch_B2: %s" % msg.strip()[:70])
            vivo = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress')).settings.name")
            check(vivo == "Alumna", "y no ha tocado el progreso")

            propio = pathlib.Path(tmp) / "copia.json"
            propio.write_text(json.dumps(fichero), encoding="utf-8")
            page.set_input_files("#import", str(propio))
            page.wait_for_selector("#yes")
            check(True, "acepta su propio archivo y pide confirmacion")

        print("\nEmpezar de cero")
        page.goto(url + "#settings")
        page.wait_for_selector("#reset")
        page.click("#reset")
        page.wait_for_selector("#reset-yes")
        page.click("#reset-yes")
        page.wait_for_selector("#who", timeout=20000)
        check(True, "tras borrar vuelve la bienvenida")
        tras = page.evaluate("() => JSON.parse(localStorage.getItem('climbenglish:progress'))")
        check(tras["settings"]["name"] == "" and not tras["words"], "el progreso ha quedado vacio")
        check(OTRA_CLAVE in claves(page), "borrar el progreso no toca los datos de la otra app")

        print("\nSin conexion")
        entrar(page, url)
        ctx.set_offline(True)
        page.goto(url)
        page.wait_for_selector(".play-big", timeout=25000)
        check(True, "la app abre sin conexion")
        # Jugar sin conexion prueba que tambien estan cacheados los JSON de data/.
        page.goto(url + "#play")
        page.wait_for_selector(".wcard .en", timeout=25000)
        check(bool(page.inner_text(".wcard .en").strip()), "y se puede jugar: el contenido sale de la copia local")
        ctx.set_offline(False)

        print("")
        print("Actualizacion automatica")
        entrar(page, url)
        page.goto(url + "#play")
        page.wait_for_selector(".wcard", timeout=25000)
        page.evaluate("() => { window.__marca = 1; }")
        antes = page.evaluate("async () => (await caches.keys()).filter(k => k.startsWith('climbenglish-'))")

        Handler.publicaciones += 1   # a partir de aqui el servidor sirve una VERSION mayor
        page.evaluate("async () => { const r = await navigator.serviceWorker.getRegistration(); await r.update(); }")
        page.wait_for_timeout(5000)
        check(page.evaluate("() => window.__marca") == 1, "una version nueva no recarga mientras esta jugando")
        check(page.evaluate("() => location.hash") == "#play", "sigue en el juego, sin interrumpir")

        page.evaluate("() => { location.hash = '#home'; }")
        page.wait_for_function("() => window.__marca === undefined", timeout=30000)
        page.wait_for_selector(".play-big", timeout=25000)
        despues = page.evaluate("async () => (await caches.keys()).filter(k => k.startsWith('climbenglish-'))")
        check(despues != antes, "al salir del juego se aplica sola: %s -> %s" % (antes, despues))
        check(len(despues) == 1, "y deja una sola cache propia: %s" % despues)
        check(OTRA_CACHE in caches_de(page), "la cache de la otra app sigue intacta tras actualizar")
        activo = page.evaluate("async () => { const r = await navigator.serviceWorker.getRegistration(); return !!r.active; }")
        check(activo, "queda un service worker activo tras la actualizacion")

        print("")
        prueba_tandas(navegador, url)
        prueba_gym(navegador, url)
        prueba_lagartija(navegador, url)
        prueba_voz(navegador, url)
        prueba_reto(navegador, url)
        prueba_juegos(navegador, url)
        prueba_punteria(navegador, url)
        prueba_intruso(navegador, url)

        print("Dias sin conexion y una semana sin abrir")
        Handler.publicaciones += 1      # se publica algo mientras la tablet esta apagada
        ctx.set_offline(True)
        page.goto(url)
        page.wait_for_selector(".play-big", timeout=25000)
        propias = page.evaluate("async () => (await caches.keys()).filter(k => k.startsWith('climbenglish-'))")
        check(len(propias) == 1, "sin conexion abre con su version de siempre, sin quedarse a medias: %s" % propias)
        page.goto(url + "#words")
        page.wait_for_selector(".mywords, .empty", timeout=20000)
        check(True, "y se puede usar con normalidad")

        ctx.set_offline(False)          # vuelve el wifi dias despues
        page.goto(url)
        page.wait_for_selector(".play-big", timeout=25000)
        page.wait_for_timeout(4000)
        page.goto(url)
        page.wait_for_selector(".play-big", timeout=25000)
        page.wait_for_timeout(3000)
        final = page.evaluate("async () => (await caches.keys()).filter(k => k.startsWith('climbenglish-'))")
        check(final != propias, "al volver la conexion se pone al dia sola: %s -> %s" % (propias, final))
        check(len(final) == 1, "y queda una sola version, nunca dos a medias: %s" % final)
        vivo = page.evaluate("() => !!document.querySelector('.play-big')")
        check(vivo, "la app sigue entera despues de todo el proceso")

        reales = [e for e in errores if "favicon" not in e.lower() and not de_red(e)]
        check(not reales, "sin errores de JavaScript (%d): %s" % (len(reales), reales[:3]))
        navegador.close()

    wd.cancel()
    srv.shutdown()
    print()
    if fallos:
        print("%d FALLOS:" % len(fallos))
        for f in fallos:
            print("  - " + f)
    else:
        print("Todo correcto.")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
