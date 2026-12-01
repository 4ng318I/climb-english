// RINCÓN DE MAYORES: ajustes, voz, micrófono y copia de seguridad del progreso.
// Esta pantalla es para adultos y está siempre en español.
import { $, esc } from '../core/util.js';
import { content } from '../core/content.js';
import { state, save, reset, status, backups, restoreBackup, APP, SCHEMA } from '../core/store.js';
import { speak, canSpeak, micSupported, voiceInfo, accentName } from '../core/speech.js';
import { exportProgress, readBackup, importProgress } from '../core/backup.js';
import { learnedWords, englishLevel, currentStage, leftToday, DAILY, NEW_WORDS, punteria, VENTANA, atascoFichas } from '../core/path.js';
import { howMany } from '../ui/nextstep.js';
import { applyTheme } from '../core/theme.js';
import { go } from '../core/nav.js';
import { header } from '../ui/layout.js';
import { domainBars } from '../ui/charts.js';
import { bubble } from '../ui/feedback.js';
import { cleanName } from './welcome.js';

// Parejas que la app escribe igual SIN serlo: la grafía no marca si la vocal es larga.
// (Las que sí son homófonas de verdad —I/eye, see/sea, to/too/two— no van aquí.)
const PAREJAS = [['a', 'are', 'a'], ['am', 'arm', 'am'], ['it', 'eat', 'it']];

const INSTALL = 'Android: Ajustes → Sistema → Idiomas → Síntesis de voz → Instalar datos de voz. Windows: Configuración → Hora e idioma → Voz → Agregar voces.';

// Los datos que la app lleva guardando desde el principio y no enseñaba en ningún sitio.
// Si acierta por encima del 90% sostenido, el ritmo le viene corto.
function ritmoReport() {
  const t = punteria();
  const dias = state.days.slice(-VENTANA).filter(d => (d.rev?.[0] || 0) > 0);
  if (!dias.length) {
    return `<p class="note">Todavía no hay repasos suficientes para decir nada.
      Los datos aparecen aquí solos en cuanto juegue unos días.</p>`;
  }
  const cajas = [0, 0, 0, 0, 0];
  for (const r of Object.values(state.words)) cajas[Math.min(4, Math.max(0, (r.box || 1) - 1))]++;
  const lapsos = state.days.slice(-VENTANA).reduce((a, d) => a + (d.lapses || 0), 0);
  // Las que más se le resisten: vistas unas cuantas veces y con mal porcentaje.
  const flojas = content.words
    .map(w => ({ w, r: state.words[w.id] }))
    .filter(x => x.r && x.r.seen >= 4 && x.r.ok / x.r.seen < 0.7)
    .sort((a, b) => a.r.ok / a.r.seen - b.r.ok / b.r.seen)
    .slice(0, 8);
  const veredicto = t.pct >= 90
    ? `<b>Acierta el ${t.pct}% en los últimos ${dias.length} días de juego.</b> Por encima del 90%
       sostenido el ritmo le viene corto: se aburre antes de que el material le exija.`
    : t.pct >= 75
      ? `<b>Acierta el ${t.pct}%.</b> Es la banda en la que el material le exige sin frustrarla:
         el ritmo está bien como está.`
      : `<b>Acierta el ${t.pct}%.</b> Por debajo del 75% conviene no acelerar: cuesta que se
         le queden, y subir el ritmo lo empeoraría.`;
  return `
    <p class="note">${veredicto}</p>
    <div class="bars">
      ${domainBars([
        { emoji: '🎯', label: 'Aciertos de los últimos ' + VENTANA + ' días', value: t.recientes, total: t.intentos },
        { emoji: '📚', label: 'Palabras descubiertas', value: learnedWords().length, total: content.words.length },
      ], 'de')}
    </div>
    <p class="note">Reparto por cajas de repaso (1 = recién vista, 5 = dominada):
      ${cajas.map((n, i) => `<b>${i + 1}:</b> ${n}`).join(' &nbsp; ')}.
      Bajadas de caja en ${VENTANA} días: <b>${lapsos}</b>.</p>
    ${flojas.length ? `<p class="note">Las que más se le resisten:
      ${flojas.map(x => `<b>${esc(x.w.en)}</b> (${x.r.ok}/${x.r.seen})`).join(', ')}.</p>` : ''}
    ${atascoReport()}
    <p class="note">Estos números no se le enseñan a ella: en «Mi progreso» ve sus aciertos
      totales, que solo suben, y una frase de ánimo. Nunca un porcentaje.</p>`;
}

// Cuánto se han quedado atrás los trucos respecto al vocabulario. Importa desde que
// existe el reto: saltarse un bloque adelanta las palabras y no adelanta las fichas.
function atascoReport() {
  const a = atascoFichas();
  const donde = a.truco || a.regla;
  if (!donde) return `<p class="note">Ya ha leído todas las fichas. No hay atasco posible.</p>`;
  const aviso = a.distancia >= 4
    ? `<b>Atasco real.</b> Lleva ${a.distancia} bloques de vocabulario por delante de las
       fichas. Los trucos son justo lo que no trae sabido de clase, así que aquí el límite
       de 1 regla y 2 trucos al día se le ha quedado corto: toca subirlo.`
    : a.distancia >= 2
      ? `Las fichas empiezan a quedarse atrás (${a.distancia} bloques). Si llega a 4, hay
         que subir el cupo diario de trucos.`
      : `Las fichas van al día con el vocabulario. Sin atasco.`;
  return `<p class="note">Va por el <b>bloque ${a.vocab}</b> de vocabulario y le toca leer
    fichas del <b>bloque ${donde}</b>. Pendientes de los bloques que ya tiene:
    <b>${a.pendientes}</b>. ${aviso}</p>`;
}

// Qué voz se está usando y con qué acento. Las grafías están escritas para un acento concreto,
// así que aquí se avisa si la voz real no es la que se ha pedido.
function voiceReport(s) {
  if (!canSpeak()) return '<p class="note">Este navegador no puede leer en voz alta.</p>';
  const info = voiceInfo();
  const wanted = accentName(info.wanted);
  if (!info.known) {
    return `<p class="note"><b>Voz en uso: no se puede saber.</b> Este dispositivo no informa de qué voces tiene.
      La app pide acento ${wanted} (${esc(info.wanted)}); si esa voz no está instalada, el sistema puede usar otra
      sin avisar. Compruébalo de oído con «Probar la voz».</p>`;
  }
  if (!info.inUse) {
    return `<p class="note"><b>⚠️ Este dispositivo no tiene ninguna voz inglesa.</b> Para no enseñar una pronunciación
      equivocada, la app NO lee en voz alta hasta que instales una. ${INSTALL}</p>
      <label class="switch"><input type="checkbox" id="force"${s.forceVoice ? ' checked' : ''}>
      <span>He pulsado «Probar la voz» y suena inglés nativo: leer de todos modos</span></label>`;
  }
  const same = info.inUse.lang === info.wanted;
  const list = info.english.map(v => `${esc(v.name)} — ${accentName(v.lang)}`).join('<br>');
  return `<p class="note"><b>Voz en uso: ${esc(info.inUse.name)}</b><br>
      <b>Acento: ${accentName(info.inUse.lang)} (${esc(info.inUse.lang)})</b></p>
    ${same ? '' : `<p class="note"><b>⚠️ Has elegido acento ${wanted}, pero este dispositivo no tiene esa voz</b> y se está
      leyendo con acento ${accentName(info.inUse.lang)}. Las grafías («suena parecido a») están escritas para el
      acento elegido, así que algunas no coincidirán con lo que se oye. ${INSTALL}</p>`}
    <p class="note">Las pistas de «suena parecido a» están escritas para acento <b>británico</b>. «Probar la voz» dice
      «I», «car» y una frase: «I» tiene que sonar «ái», y en «car» no debe oírse la r final (si se oye, la voz es americana).</p>
    <p class="note">Voces inglesas en este dispositivo (${info.english.length}):<br>${list}</p>`;
}

export default function settings(el) {
  const s = state.settings;
  const left = leftToday();
  const copias = backups();
  el.innerHTML = `${header('Rincón de mayores', '👨‍👩‍👧')}
    <section class="stage settings">
      <div class="panel">
        <h2>👧 Alumna</h2>
        <label class="field">Nombre <input id="name" type="text" maxlength="16" value="${esc(s.name)}"></label>
        <p class="note">Lleva ${learnedWords().length} de ${content.words.length} palabras. Etapa: ${esc(currentStage().name.es)}.
          Interfaz en inglés: ${englishLevel()} %.</p>
      </div>

      <div class="panel">
        <h2>🔊 Voz</h2>
        <label class="field">Acento
          <select id="voice">
            <option value="en-GB"${s.voice === 'en-GB' ? ' selected' : ''}>Británico (en-GB), recomendado</option>
            <option value="en-US"${s.voice === 'en-US' ? ' selected' : ''}>Americano (en-US)</option>
          </select></label>
        <label class="field">Velocidad
          <select id="rate">
            <option value="0.7"${s.rate <= 0.7 ? ' selected' : ''}>Lenta</option>
            <option value="0.85"${s.rate > 0.7 && s.rate < 1 ? ' selected' : ''}>Tranquila</option>
            <option value="1"${s.rate >= 1 ? ' selected' : ''}>Normal</option>
          </select></label>
        <button class="btn ghost" id="test">▶️ Probar la voz</button>
        <div id="voice-info"></div>
      </div>

      <div class="panel">
        <h2>🔍 Escuchar cualquier palabra</h2>
        <p class="note">Para comprobar cómo suena una palabra sin esperar a que la alumna la
          desbloquee. Esto no toca su progreso: ni la descubre, ni la cuenta, ni la mete en
          los repasos.</p>
        <h3 class="sub">Parejas que la app escribe IGUAL</h3>
        <p class="note">La grafía no marca si una vocal es larga o corta, así que estas parejas
          salen escritas igual aunque sean dos sonidos distintos. Toca una y las dirá seguidas,
          con una pausa en medio, para compararlas.</p>
        <div class="pairs">${PAREJAS.map(([a, b, g]) =>
          `<button class="btn ghost pair" data-a="${esc(a)}" data-b="${esc(b)}">
             🔊 ${esc(a)} / ${esc(b)} <small>las dos: «${esc(g)}»</small></button>`).join('')}</div>
        <label class="field">Buscar <input id="wsearch" type="search" placeholder="palabra en inglés o en español" autocomplete="off"></label>
        <div id="wlist" class="wlist"></div>
      </div>

      <div class="panel">
        <h2>🎤 Micrófono</h2>
        <label class="switch"><input type="checkbox" id="mic"${s.mic ? ' checked' : ''}${micSupported() ? '' : ' disabled'}>
          <span>Comparar su pronunciación con el micrófono</span></label>
        <p class="note">${micSupported()
          ? 'Aviso de privacidad: el reconocimiento de voz de Chrome envía el audio a Google para transcribirlo y necesita internet. Si lo dejas apagado, la app usa «escucha y repite» y no sale ningún dato de la tablet.'
          : 'Este navegador no tiene reconocimiento de voz. La app usa «escucha y repite».'}</p>
      </div>

      <div class="panel">
        <h2>🌙 Aspecto</h2>
        <label class="switch"><input type="checkbox" id="dark"${s.dark ? ' checked' : ''}><span>Modo oscuro</span></label>
      </div>

      <div class="panel">
        <h2>📈 ¿Le viene bien el ritmo?</h2>
        ${ritmoReport()}
      </div>

      <div class="panel">
        <h2>📅 Ritmo de aprendizaje</h2>
        <p class="note"><b>Cada partida enseña como mucho ${NEW_WORDS} palabras nuevas o 1 frase nueva.</b> Al día hay
          ${DAILY.words} palabras nuevas y ${DAILY.sentences} frases nuevas al día, que se van encadenando
          tanda a tanda sin salir de la pantalla. Hoy le quedan: <b>${esc(howMany(left.words, left.sentences) || 'nada nuevo; mañana hay más')}</b>.</p>
        <p class="note"><b>Por qué.</b> Lo que se aprende de golpe se olvida de golpe. Con pocas palabras al día, y
          haciéndolas volver en los juegos al cabo de 1, 2, 4, 8 y 16 días, se quedan. Si la app dejara aprender 40
          palabras una tarde, a la semana recordaría muy pocas y sentiría que no avanza.</p>
        <p class="note"><b>Cuando se acaba lo nuevo del día, el día no se acaba:</b> puede seguir jugando con lo que ya
          sabe (eso es justo el repaso que fija las palabras), practicar la voz y la escritura, mirar «Mis palabras» o
          ir a la canción. La app se lo dice así, sin tono de castigo. Si pregunta por qué no hay más palabras, la
          respuesta es: «porque así no se te olvidan, y mañana hay más».</p>
        <p class="note">El límite es deliberado y no se cambia desde la app.</p>
      </div>

      ${status.state === 'ok' ? '' : `<div class="panel warn">
        <h2>⚠️ Atención al progreso guardado</h2>
        <p class="note">${esc(status.msg)}</p>
        <p class="note">${status.state === 'futuro'
          ? 'Mientras tanto la app no guarda nada, para no estropear ese progreso. Abre la app con wifi para que se actualice sola.'
          : 'Se ha empezado de cero. Si tienes una copia en un archivo, puedes importarla aquí abajo.'}</p>
      </div>`}

      <div class="panel">
        <h2>🛟 Copias automáticas</h2>
        <p class="note">La app guarda sola una copia del progreso cada día, y también antes de
          actualizarlo, importarlo o borrarlo. Se conservan las dos últimas, aquí en la tablet.</p>
        ${copias.length ? `<div class="backups">${copias.map(c => `
          <div class="backup">
            <div><b>${esc(c.date)}</b> · ${c.words} palabras, ${c.sentences} frases, ${c.medals} medallas
              <small>${esc(c.motivo)}</small></div>
            <button class="btn ghost" data-restore="${esc(c.clave)}">↩️ Recuperar esta</button>
          </div>`).join('')}</div>
          <div id="restore-confirm"></div>`
          : '<p class="note">Todavía no hay ninguna copia automática: aparecerá la primera vez que se abra la app con progreso guardado.</p>'}
      </div>

      <div class="panel">
        <h2>💾 Copia del progreso</h2>
        <p class="note">El progreso se guarda solo en esta tablet. Si se borran los datos de Chrome, se pierde:
          exporta una copia de vez en cuando. ${state.lastExport ? `Última copia: ${esc(state.lastExport)}.` : 'Todavía no hay ninguna copia.'}</p>
        <div class="row">
          <button class="btn" id="export">⬇️ Exportar a archivo</button>
          <label class="btn ghost file">⬆️ Importar de archivo<input type="file" id="import" accept=".json,application/json" hidden></label>
        </div>
        <div id="confirm"></div>
        <p class="note">El archivo lleva dentro el nombre de la app («${APP}») y la versión del formato (${SCHEMA}),
          así que esta app solo acepta sus propias copias y nunca las de otra (por ejemplo Deutsch_B2).</p>
      </div>

      <div class="panel danger">
        <h2>🧹 Empezar de cero</h2>
        <p class="note">Borra todo el progreso de esta tablet: palabras, frases, medallas y el nombre. Vuelve a salir
          la bienvenida, como recién instalada. Los ajustes de voz y el tema se conservan. <b>No se puede deshacer</b>,
          así que exporta antes una copia si quieres poder volver.</p>
        <button class="btn ghost" id="reset">🧹 Borrar el progreso y empezar de cero</button>
        <div id="reset-confirm"></div>
      </div>

      <div class="panel">
        <h2>🔄 Actualizar contenido</h2>
        <p class="note">La app busca cambios sola cada vez que se abre con conexión. Si has publicado correcciones y
          no aparecen, pulsa aquí con wifi: descarga todo de nuevo. No toca el progreso.</p>
        <button class="btn ghost" id="update">🔄 Descargar la última versión</button>
      </div>
    </section>`;

  $('#name', el).onchange = e => { s.name = cleanName(e.target.value) || s.name; save(); location.reload(); };
  $('#voice', el).onchange = e => { s.voice = e.target.value; save(); go('settings'); };
  $('#rate', el).onchange = e => { s.rate = Number(e.target.value); save(); };
  $('#test', el).onclick = async () => {
    await speak('I', { force: true });
    await speak('Car. Hello! I can climb the mountain.', { force: true });
  };
  // La lista de voces llega con retraso: el informe se rellena ahora y cuando el navegador avise.
  const showVoice = () => {
    if (!el.isConnected) return window.removeEventListener('voices-ready', showVoice);
    $('#voice-info', el).innerHTML = voiceReport(s);
    if ($('#force', el)) $('#force', el).onchange = e => { s.forceVoice = e.target.checked; save(); };
  };
  showVoice();
  window.addEventListener('voices-ready', showVoice);
  const pinta = texto => {
    const q = texto.trim().toLowerCase();
    const peso = w => {
      const en = w.en.toLowerCase();
      return en === q ? 0 : en.startsWith(q) ? 1 : en.includes(q) ? 2 : 3;
    };
    const hay = !q ? [] : content.words
      .filter(w => w.en.toLowerCase().includes(q) || String(w.es).toLowerCase().includes(q))
      .sort((a, b) => peso(a) - peso(b) || a.block - b.block);
    $('#wlist', el).innerHTML = !q
      ? '<p class="note">Escribe algo para buscar entre las ' + content.words.length + ' palabras.</p>'
      : hay.length
        ? hay.slice(0, 40).map(w => `
          <div class="wrow">
            <button class="btn ghost say" data-w="${esc(w.en)}">🔊</button>
            <b>${esc(w.en)}</b> <span class="gr">«${esc(w.pron)}»</span>
            <small>${esc(w.es)} · bloque ${w.block}${w.say ? ' · a la voz se le pasa «' + esc(w.say) + '»' : ''}</small>
          </div>`).join('') + (hay.length > 40 ? `<p class="note">y ${hay.length - 40} más</p>` : '')
        : '<p class="note">Ninguna palabra del banco coincide.</p>';
  };
  pinta('');
  $('#wsearch', el).oninput = e => pinta(e.target.value);
  $('#wlist', el).onclick = e => {
    const b = e.target.closest('.say');
    if (b) speak(b.dataset.w, { force: true });
  };
  // La pareja se dice seguida, con una pausa en medio: es la única forma de comparar.
  for (const b of el.querySelectorAll('.pair')) {
    b.onclick = async () => {
      b.disabled = true;
      await speak(b.dataset.a, { force: true });
      await new Promise(r => setTimeout(r, 700));
      await speak(b.dataset.b, { force: true });
      b.disabled = false;
    };
  }
  $('#mic', el).onchange = e => { s.mic = e.target.checked; save(); };
  $('#dark', el).onchange = e => { s.dark = e.target.checked; save(); applyTheme(); };
  $('#export', el).onclick = () => { exportProgress(); bubble('Copia guardada en Descargas 💾'); };

  $('#update', el).onclick = async () => {
    if (!navigator.onLine) return bubble('Hace falta conexión a internet 📶');
    try {
      // Solo se borran las cachés de ESTA app (el origen lo comparten varias apps);
      // el progreso no se toca, porque vive en localStorage.
      for (const key of await caches.keys()) {
        if (key.startsWith('climbenglish-') || key.startsWith('ingles-a1-')) await caches.delete(key);
      }
      const reg = await navigator.serviceWorker?.getRegistration();
      await reg?.update();
    } catch { /* aunque falle, la recarga pide los archivos a la red */ }
    location.hash = '#home';
    location.reload();
  };

  for (const b of el.querySelectorAll('[data-restore]')) {
    b.onclick = () => {
      const c = copias.find(x => x.clave === b.dataset.restore);
      const box = $('#restore-confirm', el);
      box.innerHTML = `<p class="note"><b>Volver a la copia del ${esc(c.date)}</b> (${c.words} palabras,
        ${c.medals} medallas). Lo que hay ahora en la tablet (${Object.keys(state.words).length} palabras)
        se guardará a su vez como copia antes de sustituirlo.</p>
        <div class="row"><button class="btn ghost" id="rest-no">Cancelar</button>
        <button class="btn" id="rest-yes">Sí, recuperar</button></div>`;
      $('#rest-no', box).onclick = () => { box.innerHTML = ''; };
      $('#rest-yes', box).onclick = () => {
        if (restoreBackup(c.clave)) { location.hash = '#home'; location.reload(); }
        else box.innerHTML = '<p class="note">No se ha podido escribir el progreso recuperado. No se ha cambiado nada.</p>';
      };
    };
  }

  $('#reset', el).onclick = () => {
    const box = $('#reset-confirm', el);
    const n = Object.keys(state.words).length;
    box.innerHTML = `<p class="note"><b>¿Seguro? Se borrarán ${n} palabras y todo lo demás.</b></p>
      <div class="row"><button class="btn" id="reset-no">Cancelar</button>
      <button class="btn ghost" id="reset-yes">Sí, borrar todo</button></div>`;
    $('#reset-no', box).onclick = () => { box.innerHTML = ''; };
    $('#reset-yes', box).onclick = () => { reset(); location.hash = '#home'; location.reload(); };
  };

  $('#import', el).onchange = async e => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    const box = $('#confirm', el);
    try {
      const backup = await readBackup(file);
      // Importar sustituye lo que hay: se pide confirmación antes.
      box.innerHTML = `<p class="note"><b>La copia es de ${esc(backup.name || 'sin nombre')} y tiene ${backup.words} palabras
        y ${backup.sentences} frases${backup.exported ? ` (del ${esc(backup.exported)})` : ''}.</b>
        En esta tablet hay ${Object.keys(state.words).length} palabras. Al importar se sustituye el progreso actual.</p>
        <div class="row"><button class="btn ghost" id="no">Cancelar</button><button class="btn" id="yes">Sí, importar</button></div>`;
      $('#no', box).onclick = () => { box.innerHTML = ''; };
      $('#yes', box).onclick = () => { importProgress(backup); location.hash = '#home'; location.reload(); };
    } catch (err) {
      box.innerHTML = `<p class="note"><b>No se ha importado nada.</b> ${esc(err.message)}</p>`;
    }
  };
}
