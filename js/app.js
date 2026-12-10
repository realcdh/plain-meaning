import * as engine from './engine.js';

const $ = s => document.querySelector(s);
const status = $('#status');
const STRICT = 0.5;            // "only the clearest ones" operating point (measured on the Method page)
let ready = false, last = null;

const EXAMPLES = {
  work: `Hi Sam,

Can we touch base on Monday about the launch? The budget is still up in the air. The new design is on the back burner. I don't want us to drop the ball on this launch. At the end of the day, it's your call.

Also, someone spilled the beans all over the kitchen floor, and a balloon from the party is still floating up in the air by the window.

Please send me the report soon.

Thanks,
Alex`,
  school: `Dear families,

The class trip to the lake is on, come rain or shine, so please pack a coat. Any student who is under the weather that morning should stay at home.

On the first day we will play a name game to break the ice. When we are on the boat, students must stay seated and must not rock the boat.

A new lunch menu is in the pipeline. Please return the permission form as soon as possible.`,
};

// ---------- settings (stored on this device only; the text itself is never stored) ----------
const root = document.documentElement;
const saved = JSON.parse(localStorage.getItem('pm-settings') || '{}');
function applySettings() {
  root.style.setProperty('--scale', saved.scale ?? 1);
  root.dataset.theme = saved.theme || 'auto';
  root.classList.toggle('spacing', !!saved.spacing);
  root.classList.toggle('readable', !!saved.readable);
  $('#theme').value = saved.theme || 'auto';
  $('#spacing').checked = !!saved.spacing; $('#readable').checked = !!saved.readable;
  if (saved.sens) $('#sens').value = saved.sens;
}
function save() { localStorage.setItem('pm-settings', JSON.stringify(saved)); applySettings(); }
document.querySelectorAll('[data-size]').forEach(b => b.addEventListener('click', () => {
  saved.scale = Math.min(1.8, Math.max(0.85, +((saved.scale ?? 1) + 0.15 * +b.dataset.size).toFixed(2))); save();
  status.textContent = `Text size ${Math.round(saved.scale * 100)} %`;
}));
$('#theme').addEventListener('change', e => { saved.theme = e.target.value; save(); });
$('#spacing').addEventListener('change', e => { saved.spacing = e.target.checked; save(); });
$('#readable').addEventListener('change', e => { saved.readable = e.target.checked; save(); });
$('#sens').addEventListener('change', e => { saved.sens = e.target.value; save(); if (last) render(); });
applySettings();

// ---------- actions ----------
const mode = () => document.querySelector('input[name=mode]:checked').value;
document.querySelectorAll('input[name=mode]').forEach(r => r.addEventListener('change', () => { if (last) render(); }));
$('#ex-work').addEventListener('click', () => { $('#text').value = EXAMPLES.work; document.querySelector('input[value=write]').checked = true; run(); });
$('#ex-school').addEventListener('click', () => { $('#text').value = EXAMPLES.school; document.querySelector('input[value=read]').checked = true; run(); });
$('#check').addEventListener('click', run);
$('#text').addEventListener('keydown', e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) run(); });

async function run() {
  const text = $('#text').value;
  if (!text.trim()) { status.textContent = 'Paste or type some text first.'; $('#text').focus(); return; }
  if (!ready) { status.textContent = 'Still loading the model — this happens once. Try again in a moment.'; return; }
  status.textContent = 'Checking…';
  const res = await engine.analyze(text);
  last = { text, res, kept: new Set() };
  render();
  $('#results').hidden = false;
  $('#res-h').focus?.();
}

function esc(s) { return s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]); }

function visible() {
  const thr = $('#sens').value === 'strict' ? STRICT : last.res.threshold;
  return last.res.items.map(x => x.kind === 'idiom' ? { ...x, figurative: !x.name && x.p >= thr } : x);
}

function render() {
  const items = visible(); const reading = mode() === 'read';
  const shown = items.filter(x => x.kind === 'time' || x.figurative);
  const literal = items.filter(x => x.kind === 'idiom' && !x.figurative);
  const nFig = shown.filter(x => x.kind === 'idiom').length, nTime = shown.filter(x => x.kind === 'time').length;

  // text with marks
  let html = '', pos = 0;
  shown.forEach((x, i) => {
    html += esc(last.text.slice(pos, x.a));
    const kept = last.kept.has(i) ? ' kept' : '';
    html += `<mark class="${x.kind}${kept}" id="m${i}"><span class="num" aria-hidden="true">${i + 1}</span>${esc(last.text.slice(x.a, x.b))}</mark>`;
    if (reading && x.kind === 'idiom' && x.gloss) html += ` <span class="inline-gloss">(plain meaning: ${esc(x.gloss)})</span>`;
    pos = x.b;
  });
  html += esc(last.text.slice(pos));
  $('#rendered').innerHTML = html;

  $('#summary').textContent = (nFig + nTime === 0)
    ? `No figurative phrases from our list and no vague time words found. Checked in ${Math.round(last.res.ms)} ms on this device.`
    : `${nFig} figurative phrase${nFig === 1 ? '' : 's'}${nTime ? ` and ${nTime} vague time word${nTime === 1 ? '' : 's'}` : ''}. ` +
      `Checked in ${Math.round(last.res.ms)} ms on this device.` + (literal.length ? ` ${literal.length} more phrase${literal.length === 1 ? ' was' : 's were'} read as literal and left unmarked.` : '');
  // visible: short; announced: the full summary (the same sentence is already shown above the results)
  status.innerHTML = 'Done. Results are below.<span class="visually-hidden"> ' + esc($('#summary').textContent) + '</span>';

  const cards = $('#cards'); cards.innerHTML = '';
  shown.forEach((x, i) => {
    const li = document.createElement('li'); li.className = 'card ' + x.kind + (last.kept.has(i) ? ' kept' : '');
    const phrase = `“${esc(x.phrase)}”`;
    if (x.kind === 'idiom') {
      const pct = Math.round(x.p * 100);
      const meaning = x.gloss ? `<p class="gloss"><span class="k">Plain meaning:</span> ${esc(x.gloss)} <a href="${x.url}" target="_blank" rel="noopener">Wiktionary<span class="visually-hidden"> entry for ${esc(x.idiom)} (opens in a new tab)</span></a></p>`
        : `<p class="gloss"><span class="k">Plain meaning:</span> not in our dictionary. Consider saying it directly.</p>`;
      li.innerHTML = `<h3><span class="num">${i + 1}</span> ${phrase}</h3>
        <p class="why">${reading ? 'Probably not meant word for word.' : 'Reads as figurative in this sentence.'} Model estimate: ${pct} % figurative (idiom: “${esc(x.idiom)}”).</p>
        ${meaning}`;
      if (!reading) {
        const b = document.createElement('button'); b.type = 'button';
        b.textContent = last.kept.has(i) ? 'Kept — undo' : 'Keep as is';
        b.setAttribute('aria-pressed', last.kept.has(i));
        b.addEventListener('click', () => { last.kept.has(i) ? last.kept.delete(i) : last.kept.add(i); render(); document.querySelectorAll('.card button')[i]?.focus(); });
        li.append(b);
      }
    } else {
      li.innerHTML = `<h3><span class="num">${i + 1}</span> ${phrase}</h3>
        <p class="why">${reading ? 'No exact time is given. It is fine to ask: “By when do you need this?”'
        : 'No date or time is given. A reader may not know when this is due. Consider adding one, for example “by Thursday 3 pm”.'}</p>
        <p class="rule">Found by a fixed word list, not by the model.</p>`;
    }
    cards.append(li);
  });

  $('#lit').innerHTML = literal.map(x => x.name ? `<li>“${esc(x.phrase)}” — written like a name or title, so not marked.</li>` : `<li>“${esc(x.phrase)}” — model estimate ${Math.round(x.p * 100)} % figurative, so read as literal here.</li>`).join('');
  $('#lit-box').hidden = literal.length === 0;
  $('#copy-gloss').hidden = !reading || nFig === 0;
}

$('#copy-gloss').addEventListener('click', async () => {
  const items = visible().filter(x => x.kind === 'idiom' && x.figurative && x.gloss);
  let out = '', pos = 0;
  for (const x of items) { out += last.text.slice(pos, x.b) + ` [plain meaning: ${x.gloss}]`; pos = x.b; }
  out += last.text.slice(pos);
  try { await navigator.clipboard.writeText(out); status.textContent = 'Copied the text with plain meanings added.'; }
  catch { status.textContent = 'Copy was blocked by the browser. Select the marked text above instead.'; }
});

engine.load(msg => { status.textContent = msg + '…'; }).then(() => {
  ready = true; const i = engine.info();
  status.textContent = `Ready. ${i.nIdioms.toLocaleString('en')} idioms known; plain meanings for ${i.nGloss.toLocaleString('en')}.`;
}).catch(e => { status.textContent = 'The model could not load in this browser: ' + e.message; console.error(e); });
