// Finds known idiom phrases in free text, allowing the variation real writing has:
// inflection (spilled / spills), dropped or swapped articles, one or two inserted words,
// hyphenated forms, and "someone's" / "someone" slots filled by any word(s).
// Pure function, no model: used both in the browser and in node for the recall test (test/matcher_recall.mjs).

const IRREGULAR = {
  // verb forms that suffix stripping does not reach -> base form
  went: 'go', gone: 'go', goes: 'go', going: 'go', took: 'take', taken: 'take', takes: 'take', taking: 'take',
  broke: 'break', broken: 'break', brought: 'bring', bought: 'buy', caught: 'catch', came: 'come', did: 'do', done: 'do',
  does: 'do', drew: 'draw', drawn: 'draw', drove: 'drive', driven: 'drive', ate: 'eat', eaten: 'eat', fell: 'fall',
  fallen: 'fall', felt: 'feel', fought: 'fight', found: 'find', flew: 'fly', flown: 'fly', got: 'get', gotten: 'get',
  gave: 'give', given: 'give', grew: 'grow', grown: 'grow', had: 'have', has: 'have', held: 'hold', hung: 'hang',
  hit: 'hit', kept: 'keep', knew: 'know', known: 'know', laid: 'lay', led: 'lead', left: 'leave', let: 'let',
  lay: 'lie', lain: 'lie', lost: 'lose', made: 'make', meant: 'mean', met: 'meet', paid: 'pay', put: 'put',
  ran: 'run', rang: 'ring', rung: 'ring', rode: 'ride', ridden: 'ride', rose: 'rise', risen: 'rise', said: 'say',
  saw: 'see', seen: 'see', sold: 'sell', sent: 'send', set: 'set', shook: 'shake', shaken: 'shake', shot: 'shoot',
  shut: 'shut', sang: 'sing', sung: 'sing', sank: 'sink', sunk: 'sink', sat: 'sit', slept: 'sleep', spoke: 'speak',
  spoken: 'speak', spent: 'spend', spilt: 'spill', spun: 'spin', split: 'split', spread: 'spread', stood: 'stand',
  stole: 'steal', stolen: 'steal', stuck: 'stick', struck: 'strike', swept: 'sweep', swam: 'swim', swum: 'swim',
  taught: 'teach', tore: 'tear', torn: 'tear', told: 'tell', thought: 'think', threw: 'throw', thrown: 'throw',
  understood: 'understand', woke: 'wake', woken: 'wake', wore: 'wear', worn: 'wear', won: 'win', wound: 'wind',
  wrote: 'write', written: 'write', bit: 'bite', bitten: 'bite', blew: 'blow', blown: 'blow', bent: 'bend',
  bled: 'bleed', built: 'build', burnt: 'burn', burst: 'burst', cast: 'cast', cost: 'cost', cut: 'cut', dealt: 'deal',
  dug: 'dig', fed: 'feed', fled: 'flee', forgot: 'forget', forgotten: 'forget', froze: 'freeze', frozen: 'freeze',
  heard: 'hear', hid: 'hide', hidden: 'hide', hurt: 'hurt', knelt: 'kneel', lit: 'light', quit: 'quit', read: 'read',
  sought: 'seek', shone: 'shine', shrank: 'shrink', slid: 'slide', smelt: 'smell', sped: 'speed', spat: 'spit',
  swore: 'swear', sworn: 'swear', swung: 'swing', was: 'be', were: 'be', is: 'be', are: 'be', am: 'be', been: 'be',
  being: 'be', feet: 'foot', teeth: 'tooth', men: 'man', women: 'woman', children: 'child', mice: 'mouse',
  geese: 'goose', lives: 'life', knives: 'knife', wolves: 'wolf', halves: 'half', leaves: 'leaf', shelves: 'shelf',
  better: 'good', best: 'good', worse: 'bad', worst: 'bad',
};
const ARTICLES = new Set(['a', 'an', 'the']);
const FUNC = new Set(['to', 'in', 'on', 'at', 'with', 'for', 'of', 'by', 'from', 'under', 'over', 'up', 'out', 'off', 'into', 'as']);
// an inserted word ("jumped *right* on the bandwagon") may not start a new phrase ("give *you* a heads-up" is not
// "give head"); two-word idioms take no inserted article either
const NO_GAP = new Set([...FUNC, 'and', 'or', 'but', 'which', 'who',
  'i', 'you', 'he', 'she', 'it', 'we', 'they', 'is', 'are', 'was', 'were', 'be', 'will', 'would', 'can', 'could']);
const POSSESSIVE_WORDS = ['my', 'your', 'his', 'her', 'its', 'our', 'their', "one's", 'whose'];
const POSSESSIVE = new Set(POSSESSIVE_WORDS);
const DET = new Set([...ARTICLES, ...POSSESSIVE_WORDS, 'this', 'that', 'these', 'those', 'some', 'any', 'no', 'every', 'each']);
const OBJECT = new Set(['me', 'you', 'him', 'her', 'it', 'us', 'them', 'someone', 'somebody', 'everyone', 'everybody',
  'anyone', 'anybody', 'people', 'one', 'myself', 'yourself', 'himself', 'herself', 'itself', 'ourselves',
  'themselves', 'oneself']);
const SLOT_POSS = new Set(["someone's", "one's", "somebody's"]);
const SLOT_OBJ = new Set(['someone', 'somebody', 'something', 'oneself', 'one']);

export function stem(w) {
  w = w.toLowerCase().replace(/[’]/g, "'");
  if (IRREGULAR[w]) return IRREGULAR[w];
  if (w.endsWith("'s")) w = w.slice(0, -2);
  if (w.endsWith("s'")) w = w.slice(0, -1);
  const base = w;
  const tries = [];
  if (w.length > 4 && w.endsWith('ies')) tries.push(w.slice(0, -3) + 'y');
  if (w.length > 4 && w.endsWith('ied')) tries.push(w.slice(0, -3) + 'y');
  if (w.length > 5 && w.endsWith('ing')) { const s = w.slice(0, -3); tries.push(s, s + 'e', dedouble(s)); }
  if (w.length > 4 && w.endsWith('ed')) { const s = w.slice(0, -2); tries.push(s, w.slice(0, -1), dedouble(s)); }
  if (w.length > 3 && w.endsWith('es')) tries.push(w.slice(0, -2), w.slice(0, -1));
  if (w.length > 3 && w.endsWith('s') && !w.endsWith('ss')) tries.push(w.slice(0, -1));
  return tries.length ? [base, ...tries] : base;
}
function dedouble(s) { return s.length > 2 && s[s.length - 1] === s[s.length - 2] ? s.slice(0, -1) : s; }
function forms(w) { const s = stem(w); return Array.isArray(s) ? s : [s]; }

// words with character offsets; hyphens and slashes split words ("out-of-the-box")
export function words(text) {
  const out = []; const re = /[A-Za-z0-9]+(?:['’][A-Za-z]+)?/g; let m;
  while ((m = re.exec(text))) out.push({ w: m[0], a: m.index, b: m.index + m[0].length });
  return out;
}

export function compile(idiom) {
  const toks = idiom.toLowerCase().replace(/[-,!?.]/g, ' ').split(/\s+/).filter(Boolean);
  const pat = [];
  for (const t of toks) {
    if (ARTICLES.has(t)) pat.push({ kind: 'article' });
    else if (SLOT_POSS.has(t)) pat.push({ kind: 'poss' });
    else if (SLOT_OBJ.has(t) && toks.length > 2) pat.push({ kind: 'obj' });
    else pat.push({ kind: 'word', forms: new Set(forms(t).filter(x => x === t || x.length >= 3 || x === IRREGULAR[t])), raw: t });
  }
  // leading/trailing articles are optional noise; keep inner ones as optional
  while (pat.length && pat[0].kind === 'article') pat.shift();
  while (pat.length && pat[pat.length - 1].kind === 'article') pat.pop();
  const anchors = pat.filter(p => p.kind === 'word');
  // two-word idioms opening with a function word ("to a turn", "with a will") are easy to hit by accident
  // ("to turn"): there the inner article is required
  // two-word idioms that open with a preposition ("to a turn", "in the can", "on the button", "with a will") are
  // easy to hit by accident ("to turn off", "in the business"): there the inner article (or another determiner) is
  // required and no extra words may be inserted
  const loose = anchors.length <= 2 && FUNC.has(anchors[0]?.raw);
  if (loose) for (const p of pat) if (p.kind === 'article') p.required = true;
  return { idiom, pat, nWords: anchors.length, first: anchors[0], tight: loose };
}

function wordMatches(p, w) {
  const f = forms(w);
  for (const x of f) if (p.forms.has(x)) return true;
  return false;
}

// try to match pattern starting at word index i; returns end index (exclusive) or -1
function matchAt(pat, W, i, maxGap) {
  let j = i, k = 0, gaps = 0;
  while (k < pat.length) {
    const p = pat[k];
    if (j >= W.length) return -1;
    const w = W[j].w.toLowerCase().replace(/’/g, "'");
    if (p.kind === 'article') { if (ARTICLES.has(w) || (p.required && DET.has(w))) j++; else if (p.required) return -1; k++; continue; }
    if (p.kind === 'poss') {
      if (POSSESSIVE.has(w) || /'s?$/.test(w)) { j++; k++; continue; }
      // "the boss's" / "my old friend's": up to 3 words ending in a possessive
      let t = j, ok = -1; while (t < Math.min(W.length, j + 3)) { if (/'s?$/.test(W[t].w)) { ok = t; break; } t++; }
      if (ok < 0) return -1; j = ok + 1; k++; continue;
    }
    if (p.kind === 'obj') {
      // one to three words that are not the next anchor
      const next = pat.slice(k + 1).find(q => q.kind === 'word');
      let t = j + 1; let found = -1;
      while (t <= Math.min(W.length, j + 3)) { if (!next || (t < W.length && wordMatches(next, W[t].w))) { found = t; break; } t++; }
      if (found < 0) return -1; j = found; k++; continue;
    }
    // word
    if (wordMatches(p, w)) { j++; k++; continue; }
    if (k > 0 && gaps < maxGap && j > i && !NO_GAP.has(w)) { gaps++; j++; continue; }   // inserted word ("jumped right on the bandwagon")
    return -1;
  }
  return j;
}

export class Matcher {
  constructor(idioms, { maxGap = 2 } = {}) {
    this.items = idioms.map(compile).filter(c => c.nWords >= 1 && c.pat.length >= 2);
    this.maxGap = maxGap;
  }
  find(text) {
    const W = words(text); const hits = [];
    for (let i = 0; i < W.length; i++) {
      for (const c of this.items) {
        if (c.pat[0].kind === 'word' && !wordMatches(c.pat[0], W[i].w)) continue;
        if (c.pat[0].kind === 'poss' && !(POSSESSIVE.has(W[i].w.toLowerCase()) || /'s?$/.test(W[i].w))) continue;
        if (c.pat[0].kind === 'obj') continue; // patterns never start with a slot after compile in MAGPIE; skip
        const e = matchAt(c.pat, W, i, c.tight ? 0 : this.maxGap);
        if (e > i) hits.push({ idiom: c.idiom, a: W[i].a, b: W[e - 1].b, nWords: c.nWords });
      }
    }
    // keep the longest non-overlapping matches (prefer more anchor words, then earlier)
    hits.sort((x, y) => (y.nWords - x.nWords) || ((y.b - y.a) - (x.b - x.a)) || (x.a - y.a));
    const kept = [];
    for (const h of hits) if (!kept.some(k => h.a < k.b && k.a < h.b)) kept.push(h);
    return kept.sort((x, y) => x.a - y.a);
  }
}
