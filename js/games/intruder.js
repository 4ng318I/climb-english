// Cazar al intruso: tres opciones, dos son intrusas disfrazadas y una es la de verdad.
import { esc, shuffle, distinct } from '../core/util.js';
import { tamanoJuego } from '../core/path.js';
import { T } from '../core/i18n.js';
import { speak } from '../core/speech.js';
import { state } from '../core/store.js';
import { howto, pic, listenBtn } from '../ui/layout.js';
import { cheer, chime, gentle, pop } from '../ui/feedback.js';

const pool = c => {
  const seen = new Set();
  return [...c.words, ...c.learned].filter(w => !seen.has(w.id) && seen.add(w.id));
};

// Una ronda de frase: suena la frase y se elige su dibujo entre tres emojis distintos.
async function ronda(el, s, opciones, texto) {
  el.innerHTML = `${howto(texto)}
    <div class="prompt">${listenBtn(s.en, true)}</div>
    <div class="options pics">${opciones.map(o =>
      `<button class="tile opt picture" data-id="${esc(o.id)}"><span class="pic-emoji">${esc(o.emoji)}</span></button>`).join('')}</div>`;
  speak(s.en);
  let bien = true;
  await new Promise(next => {
    el.onclick = e => {
      const b = e.target.closest('.opt');
      if (!b || b.disabled) return;
      if (b.dataset.id === s.id) {
        el.onclick = null;
        b.classList.add('done');
        pop(b);
        chime();
        speak(s.en);
        setTimeout(next, 1200);
      } else {
        bien = false;
        b.disabled = true;
        b.classList.add('faded');
        gentle(T('good_try'), T('try_other'));
      }
    };
  });
  return bien;
}

export default {
  id: 'intruder',
  icon: '🕵️',
  can: c => distinct(pool(c), 3).length >= 3,

  async play(el, c) {
    const all = pool(c);
    const targets = distinct(c.words, tamanoJuego(4, 7));
    const miss = new Set();
    const hechas = [];

    // Frases con emoji distinto, para que las tres opciones no se repitan nunca.
    const vistos = new Set();
    const frases = shuffle(c.sentences || []).filter(s =>
      s.emoji && state.sentences[s.id] && !vistos.has(s.emoji) && vistos.add(s.emoji));
    const hayFrases = frases.length >= 3;
    let nf = 0;

    for (let i = 0; i < targets.length; i++) {
      if (!el.isConnected) return [];
      // Se turnan los tres modos por orden: 0 dibujo->palabra, 1 oir palabra->dibujo,
      // 2 oir frase->dibujo. Sin frases suficientes se turnan solo los dos primeros.
      const modo = i % (hayFrases ? 3 : 2);
      if (modo === 2) {
        const s_ = frases[nf % frases.length];
        const otras = frases.filter(x => x.id !== s_.id).slice(0, 2);
        nf++;
        if (otras.length === 2) {
          const bien = await ronda(el, s_, shuffle([s_, ...otras]), 'intruder_how_sentence');
          if (!bien) miss.add(s_.id);
          hechas.push(s_.id);
          continue;
        }
      }
      const w = targets[i];
      const others = distinct(all.filter(x =>
        x.id !== w.id && x.emoji !== w.emoji && x.es !== w.es && x.en.toLowerCase() !== w.en.toLowerCase()), 2);
      if (others.length < 2) continue;
      hechas.push(w.id);
      const opts = shuffle([w, ...others]);
      const byId = Object.fromEntries(opts.map(o => [o.id, o]));
      const hear = modo === 1;   // oir la palabra y elegir el dibujo

      el.innerHTML = `${howto(hear ? 'intruder_how_listen' : 'intruder_how')}
        <div class="prompt">${hear ? listenBtn(w.en, true) : pic(w, true)}</div>
        <div class="options">${opts.map(o =>
          `<button class="tile opt${hear ? ' picture' : ' word'}" data-id="${esc(o.id)}">${hear ? pic(o, true) : esc(o.en)}</button>`).join('')}</div>`;
      if (hear) speak(w.en);

      await new Promise(next => {
        el.onclick = e => {
          const b = e.target.closest('.opt');
          if (!b || b.disabled) return;
          if (b.dataset.id === w.id) {
            el.onclick = null;
            b.classList.add('done');
            pop(b);
            chime();
            speak(w.en);
            setTimeout(next, 1200);
          } else {
            miss.add(w.id);
            b.disabled = true;
            b.classList.add('faded');
            const o = byId[b.dataset.id];
            gentle(T('good_try'), T('that_is', { en: o.en, es: o.es }));
          }
        };
      });
    }
    cheer();
    await new Promise(r => setTimeout(r, 1000));
    return hechas.map(id => ({ id, ok: !miss.has(id) }));
  },
};
