"""EL PROGRESO GUARDADO NO SE PIERDE al añadir contenido nuevo.

La alumna ya usa la app en su tablet. Añadir palabras, bloques, etapas o medallas
NO puede tocar lo que ya tiene. Este test lo comprueba de la única forma que vale:
monta progresos realistas con el contenido PUBLICADO (origin/main) y los abre con
el contenido NUEVO del árbol de trabajo, pasando por load() y migrate() de verdad.

Dos progresos:
  A) a medio camino: bloques 1-9 enteros, parte del 10, medallas, racha, stats,
     canciones, retos y ui.stageSeen = 3.
  B) la etapa 7 terminada: los 20 bloques enteros, stageSeen = 7, con stage-7.

Qué se exige:
  - palabras, frases, fichas, medallas, retos, canciones, días, stats y stageSeen
    IDÉNTICOS antes y después;
  - en B, stagesDone() sigue siendo 7 y stageSeen no se mueve;
  - no hay aviso de migración (status queda en 'ok') ni copia de migración.

Sobre las copias: load() guarda SIEMPRE una copia del día si no hay una de hoy, haya
contenido nuevo o no. Eso no es una migración y no se puede evitar sin tocar el
almacén, así que lo que se exige es que no aparezca la copia «antes de pasar del
formato X al Y», que es la que delataría una migración.

Uso:  python tools/test_progress.py
"""
import json
import functools
import http.server
import os
import pathlib
import subprocess
import sys
import threading

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
BASE = "/climb-english/"
fallos = []


def ok(cond, msg):
    print(("  OK    " if cond else "  FALLO ") + msg)
    if not cond:
        fallos.append(msg)


def publicado(ruta):
    """El contenido tal y como está en origin/main, no el del árbol de trabajo."""
    r = subprocess.run(["git", "show", "origin/main:" + ruta], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit("No se puede leer %s de origin/main: %s" % (ruta, r.stderr.strip()))
    return json.loads(r.stdout)


def contenido_publicado():
    """Palabras y frases por bloque, fichas y medallas, segun origin/main."""
    idx = publicado("data/blocks.json")
    bloques = {}
    for b in idx["blocks"]:
        d = publicado("data/blocks/" + b["file"])
        bloques[b["n"]] = ([w["id"] for w in d["words"]], [s["id"] for s in d["sentences"]])
    return {
        "stages": [s["n"] for s in idx["stages"]],
        "bloques": bloques,
        "grammar": [g["id"] for g in publicado("data/grammar.json")],
        "medals": [m["id"] for m in publicado("data/medals.json")],
    }


def palabra(dia="2026-11-10"):
    return {"box": 4, "learned": dia, "due": "2027-01-15", "last": "2026-11-28",
            "ok": 7, "seen": 9, "said": 2, "written": 1}


def frase(dia="2026-11-10"):
    return {"box": 3, "learned": dia, "due": "2027-01-10", "last": "2026-11-28", "ok": 4, "seen": 5}


def progreso(pub, hasta, parcial, stageSeen, medallas):
    """Un progreso guardado realista, con el contenido PUBLICADO."""
    words, sentences = {}, {}
    for n, (ws, ss) in pub["bloques"].items():
        if n <= hasta:
            for i in ws:
                words[i] = palabra()
            for i in ss:
                sentences[i] = frase()
        elif n == parcial:
            for i in ws[:5]:
                words[i] = palabra("2026-11-27")
            for i in ss[:2]:
                sentences[i] = frase("2026-11-27")
    return {
        "v": 2, "created": "2026-10-01",
        "settings": {"name": "Alumna", "dark": True, "mic": False,
                     "voice": "en-GB", "rate": 0.85, "forceVoice": False},
        "words": words, "sentences": sentences,
        "grammar": {g: {"seen": "2026-11-20", "plays": 2} for g in pub["grammar"][:18]},
        "songs": {"apt": {"unlocked": 6, "day": "2026-11-21"}},
        "days": [{"date": "2026-11-%02d" % d, "newWords": 8, "newSentences": 3,
                  "wordSessions": 3, "sentenceSessions": 3, "minutes": 9, "grammar": 1,
                  "tricks": 2, "rev": [24, 22], "lapses": 1, "free": 1, "retoWords": 0}
                 for d in range(20, 29)],
        "medals": {m: "2026-11-15" for m in medallas},
        "retos": {"4": {"r": "pasado", "date": "2026-11-22"},
                  "7": {"r": "luego", "date": "2026-11-24"}},
        "stats": {"sessions": 61, "silly": 7, "said": 40, "written": 33, "reviews": 210,
                  "freeGames": 15, "perfect": 9, "streak": 6, "bestStreak": 23,
                  "games": {"match": 20, "memory": 14, "taps": 9}, "geckoAt": 3.5},
        "ui": {"flipped": {"great": 3}, "stageSeen": stageSeen, "rot": 11,
               "lastNew": "words", "blocksSeen": [1, 2, 3]},
        "lastVisit": "2026-11-28", "lastExport": "2026-11-26",
    }


CLAVES = ("words", "sentences", "grammar", "songs", "medals", "retos", "stats")


def abre(nav, url, guardado):
    """Abre la app con ese progreso ya guardado, usando el contenido NUEVO."""
    ctx = nav.new_context()
    ctx.add_init_script(
        "(() => { localStorage.setItem('climbenglish:progress', %s); })();"
        % json.dumps(json.dumps(guardado)))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url)
    page.wait_for_selector(".play-big", timeout=25000)
    page.wait_for_function("async () => (await import('./js/core/content.js')).content.words.length > 0",
                           timeout=25000)
    visto = page.evaluate("""async () => {
      const store = await import('./js/core/store.js');
      const path = await import('./js/core/path.js');
      return {
        estado: JSON.parse(JSON.stringify(store.state)),
        status: store.status.state,
        copias: store.backups().map(c => c.motivo || ''),
        stagesDone: path.stagesDone(),
        etapas: (await import('./js/core/content.js')).content.stages.length,
      };
    }""")
    visto["errs"] = errs
    ctx.close()
    return visto


def compara(nombre, guardado, visto):
    for k in CLAVES:
        ok(visto["estado"][k] == guardado[k], "%s: %s intacto" % (nombre, k))
    viejos, ahora = guardado["days"], visto["estado"]["days"]
    ok(ahora[:len(viejos)] == viejos,
       "%s: los %d dias guardados siguen igual" % (nombre, len(viejos)))
    ok(len(ahora) - len(viejos) <= 1,
       "%s: como mucho se anade el dia de hoy (%d -> %d)" % (nombre, len(viejos), len(ahora)))
    ok(visto["estado"]["ui"]["stageSeen"] == guardado["ui"]["stageSeen"],
       "%s: ui.stageSeen sigue en %s" % (nombre, guardado["ui"]["stageSeen"]))
    ok(visto["status"] == "ok", "%s: sin aviso de migracion (status=%s)" % (nombre, visto["status"]))
    migra = [c for c in visto["copias"] if "formato" in c.lower()]
    ok(not migra, "%s: no se ha hecho copia de migracion %s" % (nombre, migra or ""))


def main():
    from playwright.sync_api import sync_playwright
    from e2e import Handler

    print("El progreso guardado no se pierde con el contenido nuevo\n")
    pub = contenido_publicado()
    print("  contenido publicado: %d bloques, %d etapas, %d fichas, %d medallas\n"
          % (len(pub["bloques"]), len(pub["stages"]), len(pub["grammar"]), len(pub["medals"])))

    srv = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Handler, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d%s" % (srv.server_address[1], BASE)

    ETAPA7 = 20                      # la etapa 7 son los bloques 1-20, no "todos"
    medio = progreso(pub, hasta=9, parcial=10, stageSeen=3,
                     medallas=[m for m in pub["medals"]
                               if m in ("first-word", "words-100", "sentence-25",
                                        "blocks-5", "stage-1", "stage-2", "stage-3")])
    cima = progreso(pub, hasta=ETAPA7, parcial=None, stageSeen=7,
                    medallas=[m for m in pub["medals"] if m.startswith(("stage-", "words-", "blocks-"))])

    with sync_playwright() as pw:
        nav = pw.chromium.launch()

        print("A) a medio camino (bloques 1-9 y parte del 10, etapa 3)")
        va = abre(nav, url, medio)
        compara("A", medio, va)
        print("")

        print("B) con la etapa 7 terminada (los bloques 1-%d)" % ETAPA7)
        vb = abre(nav, url, cima)
        compara("B", cima, vb)
        ok(vb["stagesDone"] == 7,
           "B: stagesDone() sigue siendo 7 (sale %s, con %d etapas en el contenido)"
           % (vb["stagesDone"], vb["etapas"]))
        print("")

        errs = va["errs"] + vb["errs"]
        ok(not errs, "sin errores de JavaScript al abrir los dos progresos: %s" % errs[:2])
        nav.close()
    srv.shutdown()

    print()
    if fallos:
        print("%d FALLOS:" % len(fallos))
        for f in fallos:
            print("  - " + f)
        print("\nNO SE PUEDE PUBLICAR: corrige el CONTENIDO, no el test.")
    else:
        print("Todo correcto.")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
