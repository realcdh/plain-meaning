// In-browser engine: phrase finder + small context model. Nothing is sent anywhere: the model, its weights,
// the idiom list and the WebAssembly runtime are all files of this site.
import { env, AutoTokenizer, AutoModel } from '../vendor/transformers.min.js';
import { Matcher } from './matcher.js';

env.allowRemoteModels = false;
env.allowLocalModels = true;
env.localModelPath = new URL('../models/', import.meta.url).pathname;  // a path, not a full URL: the library joins paths and would break 'http://'
env.backends.onnx.wasm.wasmPaths = new URL('../vendor/', import.meta.url).href;
env.backends.onnx.wasm.numThreads = 1;   // GitHub Pages has no cross-origin isolation

const MODEL_ID = 'Xenova/all-MiniLM-L6-v2';
let tokenizer, model, weights, idioms, glossOf, matcher;

// Rule list, not AI: time words that give no date. Shown separately and labelled as a rule.
export const VAGUE_TIME = [
  'as soon as possible', 'asap', 'when you get a chance', 'when you get the chance', 'when you have a chance',
  'when you can', 'at some point', 'at your earliest convenience', 'in due course', 'in a bit', 'in a while',
  'shortly', 'soon', 'sometime', 'some time soon', 'later on', 'end of day', 'eod', 'in the near future', 'promptly',
];

export async function load(onProgress = () => {}) {
  const base = new URL('../data/', import.meta.url);
  onProgress('Loading phrase list');
  [weights, idioms] = await Promise.all([
    fetch(new URL('model.json', base)).then(r => r.json()),
    fetch(new URL('idioms.json', base)).then(r => r.json()),
  ]);
  glossOf = new Map(idioms.map(x => [x.idiom, x]));
  matcher = new Matcher(idioms.map(x => x.idiom));
  onProgress('Loading the language model (23 MB, once)');
  tokenizer = await AutoTokenizer.from_pretrained(MODEL_ID);
  model = await AutoModel.from_pretrained(MODEL_ID, { dtype: 'q8', device: 'wasm' });
  onProgress('Ready');
}

function ntok(text) { return text ? tokenizer.encode(text, { add_special_tokens: false }).length : 0; }

async function hidden(text) {
  const inputs = await tokenizer(text, { truncation: true, max_length: 256 });
  const out = await model(inputs);
  const t = out.last_hidden_state; const [, L, H] = t.dims;
  return { h: t.data, L, H };
}

function meanRows(h, H, rows) {
  const v = new Float32Array(H);
  for (const r of rows) for (let k = 0; k < H; k++) v[k] += h[r * H + k];
  for (let k = 0; k < H; k++) v[k] /= Math.max(1, rows.length);
  return v;
}
function range(a, b) { const r = []; for (let i = a; i < b; i++) r.push(i); return r; }

const aloneCache = new Map();
async function aloneVec(idiom) {
  if (aloneCache.has(idiom)) return aloneCache.get(idiom);
  const { h, L, H } = await hidden(idiom);
  const v = meanRows(h, H, range(1, L - 1));
  aloneCache.set(idiom, v); return v;
}

// probability that the phrase at [a,b) of `sentence` is used figuratively
export async function score(sentence, a, b, idiom, cache = new Map()) {
  let enc = cache.get(sentence);
  if (!enc) { enc = await hidden(sentence); cache.set(sentence, enc); }
  const { h, L, H } = enc;
  const s = 1 + ntok(sentence.slice(0, a)); const e = Math.min(L - 1, 1 + ntok(sentence.slice(0, b)));
  const span = meanRows(h, H, range(Math.min(s, L - 2), Math.max(e, Math.min(s, L - 2) + 1)));
  const sent = meanRows(h, H, range(0, L));
  let n = 0; for (const x of sent) n += x * x; n = Math.sqrt(n) || 1;
  const alone = await aloneVec(idiom);
  const w = weights.w; let z = weights.b;
  for (let k = 0; k < H; k++) z += w[k] * span[k] + w[H + k] * (sent[k] / n) + w[2 * H + k] * (span[k] - alone[k]);
  return 1 / (1 + Math.exp(-z));
}

export function sentences(text) {
  const out = []; const re = /[^.!?\n]+(?:[.!?]+["')\]]*|\n|$)/g; let m;
  while ((m = re.exec(text))) { if (m[0].trim()) out.push({ s: m[0], a: m.index }); if (m.index === re.lastIndex) re.lastIndex++; }
  return out;
}

export function vagueTime(text) {
  const hits = []; const low = text.toLowerCase();
  for (const p of [...VAGUE_TIME].sort((x, y) => y.length - x.length)) {
    const re = new RegExp('\\b' + p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\b', 'g'); let m;
    while ((m = re.exec(low))) {
      const a = m.index, b = a + p.length;
      if (!hits.some(h => a < h.b && h.a < b)) hits.push({ a, b, phrase: text.slice(a, b), kind: 'time' });
    }
  }
  return hits.sort((x, y) => x.a - y.a);
}

// "Basket Case 2", "Banana Republic coupons", "a band called Rock Bottom": a phrase written in Title Case (two or more
// capitalised words, not ALL CAPS) is almost always a name or title, which the model would read as the idiom
// (21 of 27 such rows marked in SemEval-2022 web sentences — analysis/10_outside.py), so it is not marked.
const SMALL = new Set(['a', 'an', 'the', 'of', 'and', 'or', 'in', 'on', 'at', 'to', 'for', 'by', 'with']);
export function looksLikeName(phrase) {
  const w = phrase.match(/[A-Za-z][A-Za-z']*/g) || [];
  const big = w.filter(x => !SMALL.has(x.toLowerCase()));
  if (big.length < 2 || phrase === phrase.toUpperCase()) return false;
  return big.every(x => x[0] === x[0].toUpperCase());
}

// full analysis of a text: every known phrase found, with its figurative probability and plain meaning
export async function analyze(text, { threshold } = {}) {
  const thr = threshold ?? weights.threshold;
  const t0 = performance.now();
  const cache = new Map(); const out = [];
  for (const { s, a: off } of sentences(text)) {
    for (const h of matcher.find(s)) {
      const p = await score(s, h.a, h.b, h.idiom, cache);
      const g = glossOf.get(h.idiom) || {};
      const phrase = text.slice(off + h.a, off + h.b); const name = looksLikeName(phrase);
      out.push({ kind: 'idiom', a: off + h.a, b: off + h.b, phrase, idiom: h.idiom,
        p, name, figurative: !name && p >= thr, gloss: g.gloss || null, url: g.url || null });
    }
  }
  const time = vagueTime(text).filter(t => !out.some(o => t.a < o.b && o.a < t.b));
  return { items: [...out, ...time].sort((x, y) => x.a - y.a), ms: performance.now() - t0, threshold: thr };
}

export function info() { return { threshold: weights.threshold, nIdioms: idioms.length, nGloss: idioms.filter(x => x.gloss).length }; }
