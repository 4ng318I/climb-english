// Panel principal. El botón de jugar es el más grande, con diferencia.
import { $, esc, pick, dayKey, daysBetween } from '../core/util.js';
import { state, save } from '../core/store.js';
import { T, t, tt } from '../core/i18n.js';
import { currentStage, learnedWords, leftToday, retoDeHoy } from '../core/path.js';
import { go } from '../core/nav.js';
import { applyTheme } from '../core/theme.js';
import { bubble } from '../ui/feedback.js';
import { voiceBlocked, notBritish } from '../core/speech.js';
import { shortGoal, todayShort } from '../ui/nextstep.js';

const TILES = [
  ['pron', '🗣️', 'pron_title'],
  ['write', '✍️', 'write_title'],
  ['grammar', '📚', 'grammar_title'],
  ['song', '🎵', 'song_title'],
  ['words', '📒', 'mywords_title'],
  ['progress', '📊', 'progress_title'],
];

export default function home(el) {
  const name = state.settings.name;
  const now = dayKey();
  const firstEver = !state.lastVisit;
  const away = state.lastVisit ? daysBetween(state.lastVisit, now) : 0;
  // Si lleva días sin entrar se la recibe con alegría, sin contadores ni reproches.
  const hello = firstEver ? 'hello_first' : away >= 3 ? 'hello_back' : pick(['hello_1', 'hello_2', 'hello_3']);
  state.lastVisit = now;
  save();

  // El botón grande dice lo que de verdad va a dar hoy, no un título genérico.
  const nuevo = leftToday();
  const hayNuevo = nuevo.words > 0 || nuevo.sentences > 0;
  const stage = currentStage();
  const n = learnedWords().length;
  const reto = retoDeHoy();
  el.innerHTML = `
    <header class="home-top">
      <div class="hello"><span class="mascot big">🦎</span><div class="speech">${T(hello, { name })}</div></div>
      <button class="round" id="dark" aria-label="Modo oscuro">${state.settings.dark ? '☀️' : '🌙'}</button>
    </header>
    <div class="alert" id="voice-alert" hidden></div>
    ${reto ? `<button class="reto-offer" data-go="challenge" data-arg="${reto.n}">
      <span class="ro-emoji">🎯</span>
      <span class="ro-text"><b>${T('reto_offer', { block: tt(reto.title) })}</b>
        <small>${esc(t('reto_offer_sub'))}</small></span>
    </button>` : ''}
    <div class="big-row">
      <button class="play-big" data-go="play">
        <span class="pb-emoji">${hayNuevo ? '✨' : '🎮'}</span>
        <span class="pb-text">${T(hayNuevo ? 'learn_new' : 'review_play')}</span>
        <span class="pb-sub">${esc(todayShort())}</span>
      </button>
      <button class="play-big gym-big" data-go="gym">
        <span class="pb-emoji">🧗</span><span class="pb-text">${T('gym_title')}</span>
        <span class="pb-sub">${esc(t('gym_sub'))}</span>
      </button>
    </div>
    <nav class="tiles">${TILES.map(([route, emoji, key], i) => `
      <button class="home-tile t${i + 1}" data-go="${route}"><span class="ht-emoji">${emoji}</span><span>${T(key)}</span></button>`).join('')}
    </nav>
    <footer class="home-foot">
      <span class="where">${stage.emoji} ${tt(stage.name)}${n ? ` · ${n} ${t('words')}` : ''}<small>${shortGoal()}</small></span>
      <button class="why" data-go="why">❓ ${t('why_button')}</button>
      <button class="grown" id="grown">👨‍👩‍👧 ${t('grownups')}</button>
    </footer>`;

  // Las voces llegan con retraso: se comprueba ahora y cuando el navegador avise.
  const checkVoice = () => {
    if (!el.isConnected) return window.removeEventListener('voices-ready', checkVoice);
    const box = $('#voice-alert', el);
    box.textContent = voiceBlocked() ? '🔇 ' + t('voice_missing') : notBritish() ? '🔊 ' + t('voice_accent') : '';
    box.hidden = !box.textContent;
  };
  checkVoice();
  window.addEventListener('voices-ready', checkVoice);

  $('#dark', el).onclick = () => {
    state.settings.dark = !state.settings.dark;
    save();
    applyTheme();
    $('#dark', el).textContent = state.settings.dark ? '☀️' : '🌙';
  };

  // Rincón de mayores: hay que mantener pulsado, para que la alumna no entre sin querer.
  const grown = $('#grown', el);
  let hold = null;
  const cancel = () => { clearTimeout(hold); hold = null; grown.classList.remove('holding'); };
  grown.onpointerdown = () => {
    grown.classList.add('holding');
    hold = setTimeout(() => { cancel(); go('settings'); }, 1500);
  };
  grown.onpointerup = () => { if (hold) bubble(t('grownups_hold')); cancel(); };
  grown.onpointerleave = cancel;
  grown.oncontextmenu = e => e.preventDefault();
}
