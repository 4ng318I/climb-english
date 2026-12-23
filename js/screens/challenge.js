// EL RETO DEL BLOQUE: demostrar que ya sabes estas palabras y saltártelas.
//
// Por qué existe: la alumna llega sabiendo cosas de clase (los números, los colores) y tener
// que aprenderlas otra vez a 8 palabras al día la aburre y la desmotiva. Aquí lo
// demuestra y sigue. El camino no desaparece: el mapa, las etapas y las medallas
// siguen contando igual, solo que no repite lo que ya sabe.
//
// Reglas del reto (ver también APROBADO en path.js):
//  - Entra el bloque ENTERO, no una muestra: así cada palabra que se salta es una que
//    ha demostrado, y no hay que elegir entre saltar todo o nada.
//  - Tres opciones por palabra, nunca dos: a boleo serían la mitad.
//  - Un solo intento por bloque: si se pudiera repetir, bastaría con insistir.
//  - Hay que acertar el 80% del bloque. Por debajo no se marca NADA y lo aprende como
//    siempre: tocando al azar se saca un tercio, así que el 80% no sale por suerte.
//  - Las acertadas entran en la CAJA 1, como cualquier palabra recién aprendida. Se
//    salta la presentación, no el repaso: si alguna coló por suerte, mañana vuelve en
//    los juegos y baja sola. El repaso espaciado es la red.
//
// El tono importa tanto como las reglas: al superarlo tiene que sentirse lista, no
// examinada; y por debajo del 80% no puede leerse como un suspenso. Por eso no se
// enseña ninguna nota, ni cuántas falló, ni nada que se parezca a una corrección.
import { $, esc, shuffle } from '../core/util.js';
import { content, blockWords } from '../core/content.js';
import { state, save, today } from '../core/store.js';
import { T, tt } from '../core/i18n.js';
import { APROBADO, checkMedals } from '../core/path.js';
import { introduce } from '../core/srs.js';
import { header } from '../ui/layout.js';
import { go } from '../core/nav.js';
import { cheer, chime, confetti, pop } from '../ui/feedback.js';

const bloqueDe = n => content.blocks.find(b => b.n === Number(n));

export default async function challenge(el, arg) {
  const b = bloqueDe(arg);
  const palabras = b ? blockWords(b.n) : [];
  // Si ya se jugó, o el bloque está empezado, no hay reto que valer: a casa.
  if (!b || palabras.length < 3 || palabras.some(w => state.words[w.id])) return go('home');

  const top = header(tt(b.title), b.emoji);
  const frame = inner => { el.innerHTML = `${top}<section class="stage reto">${inner}</section>`; };

  // 1. Qué va a pasar, en sus términos.
  frame(`
    <div class="idea">
      <div class="big-emoji">🎯</div>
      <p>${T('reto_intro', { block: tt(b.title) })}</p>
    </div>
    <div class="row">
      <button class="btn ghost" data-go="home">${T('reto_later')}</button>
      <button class="btn" id="vamos">🎯 ${T('reto_go')}</button>
    </div>`);

  const empieza = await new Promise(res => {
    el.onclick = e => {
      if (e.target.closest('#vamos')) { el.onclick = null; res(true); }
      else if (e.target.closest('[data-go]')) { apunta(b, 'luego'); res(false); }
    };
  });
  if (!empieza || !el.isConnected) return;

  // 2. Una ronda por palabra del bloque, con tres opciones.
  const orden = shuffle(palabras.slice());
  const acertadas = [];
  for (let i = 0; i < orden.length; i++) {
    if (!el.isConnected) return;
    const w = orden[i];
    // Los señuelos salen del mismo bloque: se parecen de tema y no se descartan solos.
    const senuelos = shuffle(palabras.filter(x => x.id !== w.id)).slice(0, 2);
    const opciones = shuffle([w, ...senuelos]);
    frame(`
      <div class="reto-barra"><i style="width:${Math.round(100 * i / orden.length)}%"></i></div>
      <div class="prompt big">
        <span class="pic-emoji">${esc(w.emoji || '⭐')}</span>
        <span class="pic-es">${esc(w.es)}</span>
      </div>
      <div class="options">${opciones.map(o =>
        `<button class="tile opt word" data-id="${esc(o.id)}">${esc(o.en)}</button>`).join('')}</div>`);
    const bien = await new Promise(res => {
      el.onclick = e => {
        const btn = e.target.closest('.opt');
        if (!btn) return;
        el.onclick = null;
        const ok = btn.dataset.id === w.id;
        btn.classList.add(ok ? 'done' : 'faded');
        if (ok) { pop(btn); chime(); }
        // No se corrige ni se enseña la buena: esto no es una clase, es una prueba
        // suya. Lo que falle lo va a aprender entero dentro de un rato.
        setTimeout(() => res(ok), ok ? 320 : 260);
      };
    });
    if (bien) acertadas.push(w);
  }
  if (!el.isConnected) return;

  // 3. El final. Sin notas, sin cuántas falló, sin nada que parezca una corrección.
  const pasa = acertadas.length >= Math.ceil(palabras.length * APROBADO);
  const todas = acertadas.length === palabras.length;

  if (pasa) {
    const day = today();
    for (const w of acertadas) {
      if (state.words[w.id]) continue;
      introduce(state.words, w.id);          // caja 1: se salta la presentación, no el repaso
      day.retoWords = (day.retoWords || 0) + 1;
    }
    apunta(b, 'pasado');
    checkMedals();
    save();
    cheer();
    confetti(26);
    frame(`
      <div class="finish">
        <div class="big-emoji">🏅</div>
        <h2>${T(todas ? 'reto_win_all' : 'reto_win')}</h2>
        <p class="note">${T('reto_win_note')}</p>
        <div class="row">
          <button class="btn ghost" data-go="progress">🗺️ ${T('map_title')}</button>
          <button class="btn" data-go="play">✨ ${T('learn_new')}</button>
        </div>
      </div>`);
    return;
  }

  // Por debajo del 80% no se marca nada y lo aprende como siempre. Ni «no has
  // aprobado», ni un número: solo qué viene ahora, que es lo de todos los días.
  apunta(b, 'no');
  save();
  chime();
  frame(`
    <div class="finish">
      <div class="big-emoji">🧗‍♀️</div>
      <h2>${T('reto_keep')}</h2>
      <p class="note">${T('reto_keep_note')}</p>
      <button class="btn" data-go="play">✨ ${T('learn_new')}</button>
    </div>`);
}

function apunta(b, r) {
  state.retos[b.n] = { r, date: today().date };
  save();
}
