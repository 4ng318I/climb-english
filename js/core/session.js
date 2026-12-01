// Arma cada sesión de juego: como mucho 3 palabras nuevas O 1 frase nueva,
// más repaso disfrazado de juego. Nunca hay "cola pendiente" a la vista.
import { content } from './content.js';
import { state, today, save } from './store.js';
import { introduce, result, dueIds } from './srs.js';
import { learnedWords, learnedSentences, nextWords, nextSentence, newToday, leftToday, NEW_WORDS, nivelJuego } from './path.js';
import { shuffle } from './util.js';
import match from '../games/match.js';
import intruder from '../games/intruder.js';
import scramble from '../games/scramble.js';
import taps from '../games/taps.js';
import memory from '../games/memory.js';
import silly from '../games/silly.js';

export const GAMES = [match, intruder, scramble, taps, memory, silly];

// El repaso crece con los juegos: si emparejar quiere 7 parejas y la sesión solo trae
// 6 palabras, el juego se queda corto igual. El cuello de botella era este.
export const REVIEW = () => 5 + nivelJuego() * 2;
const SUELO = () => 6 + nivelJuego() * 2;      // palabras mínimas en la sesión

// Y al crecer los juegos, bajan las partidas por sesión: se cambia repetición por
// profundidad para que la sesión siga durando de 5 a 10 minutos. Sin esto, juegos más
// grandes Y las mismas cuatro partidas alargarían la sesión casi a la mitad más.
export const juegosPorSesion = () => (nivelJuego() >= 2 ? 3 : 4);

export function makePlan() {
  // Cada sesión trae 3 palabras nuevas O 1 frase nueva, alternando. Las palabras y las
  // frases tienen cada una su tope diario (ver DAILY en path.js).
  const left = leftToday();
  // La última tanda del día puede traer menos de 3, si es lo que queda de cupo.
  const words = nextWords(Math.min(NEW_WORDS, left.words));
  const sentence = left.sentences ? nextSentence() : null;
  let newWords = [], newSentence = null;
  if (sentence && (state.ui.lastNew === 'words' || !words.length)) newSentence = sentence;
  else newWords = words;

  // Repaso: primero lo que toca hoy; si falta, lo que la alumna tiene menos visto.
  const fresh = new Set(newWords.map(w => w.id));
  const review = dueIds(state.words, REVIEW()).map(id => content.wordById.get(id)).filter(Boolean);
  if (newSentence) {
    for (const id of newSentence.words) {
      const w = content.wordById.get(id);
      if (w && !review.includes(w) && review.length < REVIEW() + 2) review.push(w);
    }
  }
  const need = Math.max(0, SUELO() - newWords.length - review.length);
  if (need) {
    const rest = shuffle(learnedWords().filter(w => !review.includes(w)))
      .sort((a, b) => state.words[a.id].box - state.words[b.id].box);
    review.push(...rest.slice(0, need));
  }

  const dueS = dueIds(state.sentences, 3).map(id => content.sentenceById.get(id)).filter(Boolean);
  const sentences = [...(newSentence ? [newSentence] : []), ...dueS];
  if (sentences.length < 3) {
    sentences.push(...shuffle(learnedSentences().filter(s => !sentences.includes(s))).slice(0, 3 - sentences.length));
  }

  return { newWords, newSentence, words: [...newWords, ...review], sentences, fresh };
}

// Elige los juegos de la sesión, rotando para que no se repita siempre el mismo orden.
export function pickGames(ctx) {
  const ok = GAMES.filter(g => g.can(ctx));
  if (!ok.length) return [];
  const start = state.ui.rot % ok.length;
  const order = [...ok.slice(start), ...ok.slice(0, start)];
  const chosen = order.slice(0, juegosPorSesion());
  if (ctx.newSentence && scramble.can(ctx) && !chosen.includes(scramble)) chosen[0] = scramble;
  state.ui.rot = (state.ui.rot + chosen.length) % 60;
  return chosen;
}

export function learnWords(words) {
  const day = today();
  for (const w of words) {
    if (state.words[w.id]) continue;
    introduce(state.words, w.id);
    day.newWords++;
  }
  day.wordSessions = (day.wordSessions || 0) + 1;
  state.ui.lastNew = 'words';
  save();
}

export function learnSentence(s) {
  introduce(state.sentences, s.id);
  const day = today();
  day.sentenceSessions = (day.sentenceSessions || 0) + 1;
  day.newSentences = (day.newSentences || 0) + 1;
  state.ui.lastNew = 'sentence';
  save();
}

// Apunta lo que ha pasado en un juego: [{ id, ok }].
export function record(results) {
  for (const r of results || []) {
    result(state.words[r.id] || state.sentences[r.id], r.ok);
    // Racha de aciertos seguidos, para las medallas. Un tropiezo la pone a cero, pero
    // eso no se le enseña: solo se celebra cuando sube.
    if (r.ok) {
      state.stats.streak++;
      if (state.stats.streak > state.stats.bestStreak) state.stats.bestStreak = state.stats.streak;
    } else {
      state.stats.streak = 0;
    }
  }
  save();
}

// Apunta que se ha jugado a un minijuego (para la medalla de "los has probado todos").
export function playedGame(id) {
  const g = state.stats.games;
  g[id] = (g[id] || 0) + 1;
  save();
}

// ¿Ha salido la partida entera sin un solo tropiezo?
// --- El rocódromo: entrenamiento libre con lo que ya sabe ---

// Cada ronda mezcla lo que toca repasar hoy con un puñado de palabras al azar, así que
// entrenar de verdad sirve: alimenta las mismas cajas del repaso espaciado.
export function makeFreePlan() {
  const learned = learnedWords();
  const due = dueIds(state.words, 4 + nivelJuego()).map(id => content.wordById.get(id)).filter(Boolean);
  const resto = shuffle(learned.filter(w => !due.includes(w)))
    .slice(0, Math.max(0, SUELO() + 2 - due.length));
  return {
    newWords: [], newSentence: null, fresh: new Set(),
    words: shuffle([...due, ...resto]),
    sentences: shuffle(learnedSentences()).slice(0, 4),
    learned,
  };
}

// Minijuegos que se pueden jugar con ese material.
export const freeGames = plan => GAMES.filter(g => g.can(plan));

// Una partida del rocódromo.
export function recordFree(gameId) {
  state.stats.freeGames++;
  today().free++;
  playedGame(gameId);
}

export const sinFallos = results => results.length > 0 && results.every(r => r.ok);
