// Recall of the phrase finder on every MAGPIE (filtered) sentence: is the annotated idiom found where the
// annotators marked it? node test/matcher_recall.mjs <MAGPIE jsonl> [out.json]
import fs from 'node:fs';
import { Matcher } from '../js/matcher.js';
const [file, out] = process.argv.slice(2);
const rows = fs.readFileSync(file, 'utf8').trim().split('\n').map(JSON.parse);
const m = new Matcher([...new Set(rows.map(r => r.idiom))]);
const by = {}; let hit = 0, t0 = Date.now();
for (const r of rows) {
  const s = r.context[2];
  const a = Math.min(...r.offsets.map(o => o[0])), b = Math.max(...r.offsets.map(o => o[1]));
  const ok = m.find(s).some(h => h.idiom === r.idiom && h.a < b && a < h.b);
  hit += ok;
  const v = by[r.variant_type] ||= { n: 0, hit: 0 }; v.n++; v.hit += ok;
}
const res = { n: rows.length, recall: hit / rows.length, by_variant: by, ms_per_sentence: (Date.now() - t0) / rows.length };
console.log(JSON.stringify(res, null, 1));
if (out) fs.writeFileSync(out, JSON.stringify(res, null, 1));
