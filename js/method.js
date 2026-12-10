const r = await fetch(new URL('../data/results.json', import.meta.url)).then(x => x.json());
const pct = v => (v * 100).toFixed(1) + ' %';
const ci = c => c ? ` [${(c[0] * 100).toFixed(0)}–${(c[1] * 100).toFixed(0)} %]` : '';
const set = (k, v) => document.querySelectorAll(`[data-r="${k}"]`).forEach(e => { e.textContent = v; });
set('types', r.glosses.types.toLocaleString('en')); set('types2', r.glosses.types.toLocaleString('en') + ' idioms');
set('gloss', `${r.glosses.with_gloss.toLocaleString('en')} of ${r.glosses.types.toLocaleString('en')}`);
set('matcher', `${pct(r.matcher.recall)} (n = ${r.matcher.n.toLocaleString('en')})`);
set('n', r.matcher.n.toLocaleString('en'));

const NAMES = { 'B1_flag_every_hit': 'Baseline 1 — underline every dictionary hit', 'B2_per_idiom_majority': 'Baseline 2 — majority label of that idiom in training',
  'span': 'Model: idiom words in context', 'span+sent': 'Model: + whole sentence', 'span+sent+shift': 'Model used in the app: + shift from the idiom alone' };
const TITLE = { random: 'Random split — idioms seen in training (this is how the app works: it only looks for listed idioms)',
  type: 'Type split — idioms never seen in training (harder: how well it generalises)' };
let html = '';
for (const run of r.experiment.runs) {
  html += `<table><caption>${TITLE[run.split]} · test n = ${run.sizes.test.toLocaleString('en')}, ${pct(run.test_literal_share)} literal</caption>
  <thead><tr><th scope="col">Method</th><th scope="col">False alarms</th><th scope="col">Figurative caught</th><th scope="col">Accuracy</th><th scope="col">Literal F1</th></tr></thead><tbody>`;
  const rows = [...Object.entries(run.baselines).filter(([k]) => NAMES[k]), ...Object.entries(run.models)];
  for (const [k, m] of rows) {
    const strong = k === 'span+sent+shift' ? ' style="font-weight:700"' : '';
    html += `<tr${strong}><th scope="row">${NAMES[k]}</th><td>${pct(m.false_alarm_rate)}${ci(m.false_alarm_ci95)}</td><td>${pct(m.figurative_recall)}${ci(m.figurative_recall_ci95)}</td><td>${pct(m.accuracy)}</td><td>${m.literal_f1.toFixed(3)}</td></tr>`;
  }
  if (run.split === 'random' && r.strict_0_5_random_test) {
    const m = r.strict_0_5_random_test;
    html += `<tr><th scope="row">App setting “Only the clearest ones” (threshold 0.5)</th><td>${pct(m.false_alarm_rate)}${ci(m.false_alarm_ci95)}</td><td>${pct(m.figurative_recall)}</td><td>${pct(m.accuracy)}</td><td>${m.literal_f1.toFixed(3)}</td></tr>`;
  }
  html += '</tbody></table>';
}
document.getElementById('tables').innerHTML = html;
