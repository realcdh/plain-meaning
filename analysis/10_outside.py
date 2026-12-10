# -*- coding: utf-8 -*-
"""Two checks outside MAGPIE's British-text domain, both run through the real app engine in Chromium.

A. Workplace email (problem size): 2,000 emails sampled (seed 7) from the Enron corpus as released in AESLC
   (Zhang & Tetreault, ACL 2019; https://huggingface.co/datasets/Yale-LILY/aeslc, train split). For each email:
   does it contain a listed idiom, does the model mark one as figurative, does it contain a vague time word.
   Only counts and idiom names are written — no email text.
B. Web sentences with labels (domain shift): SemEval-2022 Task 2 subtask A, English rows whose MWE is on our list
   (train_zero_shot + train_one_shot + dev with dev_gold; https://github.com/H-TayyarMadabushi/SemEval_2022_Task2-idiomaticity).
   Label 1 = not idiomatic (literal or a name), 0 = idiomatic. A literal row is a false alarm if the app marks it;
   an idiomatic row is caught if the app marks it (a phrase the finder misses counts as not marked).

  python3 10_outside.py http://127.0.0.1:<port>/   → result_outside.json
"""
import collections, csv, json, os, random, sys
import pandas as pd
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, 'data', 'outside')
N_EMAIL, SEED = 2000, 7

emails = pd.read_parquet(os.path.join(D, 'aeslc_train.parquet'))['email_body'].tolist()
random.Random(SEED).shuffle(emails)
emails = [e[:4000] for e in emails[:N_EMAIL]]

ours = {i['idiom'].lower() for i in json.load(open(os.path.join(HERE, '..', 'proto', 'data', 'idioms.json')))}
gold = {r['ID']: r['Label'] for r in csv.DictReader(open(os.path.join(D, 'dev_gold.csv')))}
sem = []
for f in ('train_zero_shot.csv', 'train_one_shot.csv', 'dev.csv'):
    for r in csv.DictReader(open(os.path.join(D, f))):
        if r['Language'] == 'EN' and r['MWE'].lower() in ours:
            lab = r.get('Label') or gold.get(r.get('ID', ''), '')
            if lab in ('0', '1'):
                sem.append({'mwe': r['MWE'].lower(), 'literal': lab == '1', 'text': r['Target']})

JS = """async (texts) => { const e = await import('./js/engine.js'); const out = [];
  for (const t of texts) { const r = await e.analyze(t);
    out.push(r.items.map(x => ({kind: x.kind, idiom: x.idiom || null, a: x.a, b: x.b, p: x.p ?? null,
      fig: x.kind === 'idiom' ? x.figurative : null, raw: x.kind === 'idiom' ? x.p >= r.threshold : null}))); }
  return out; }"""

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); pg.goto(sys.argv[1].rstrip('/') + '/index.html')
    pg.wait_for_function("document.getElementById('status').textContent.startsWith('Ready')", timeout=180000)
    em = []
    for i in range(0, len(emails), 100):
        em += pg.evaluate(JS, emails[i:i + 100])
    se = pg.evaluate(JS, [s['text'] for s in sem])
    b.close()

has_idiom = sum(any(x['kind'] == 'idiom' for x in r) for r in em)
has_fig = sum(any(x['kind'] == 'idiom' and x['fig'] for x in r) for r in em)
has_time = sum(any(x['kind'] == 'time' for x in r) for r in em)
freq = collections.Counter(x['idiom'] for r in em for x in r if x['kind'] == 'idiom' and x['fig'])
hits = sum(1 for r in em for x in r if x['kind'] == 'idiom')
figs = sum(1 for r in em for x in r if x['kind'] == 'idiom' and x['fig'])
A = {'n_emails': len(em), 'with_listed_idiom': has_idiom, 'with_figurative_mark': has_fig, 'with_vague_time': has_time,
     'idiom_hits': hits, 'marked_figurative': figs, 'top_marked': freq.most_common(15)}

lit = [s for s, r in zip(sem, se) if s['literal']]
fig = [s for s, r in zip(sem, se) if not s['literal']]
marked = lambda s, r: any(x['kind'] == 'idiom' and x['fig'] and x['idiom'] == s['mwe'] for x in r)
found = lambda s, r: any(x['kind'] == 'idiom' and x['idiom'] == s['mwe'] for x in r)
marked_raw = lambda s, r: any(x['kind'] == 'idiom' and x['raw'] and x['idiom'] == s['mwe'] for x in r)
fa = sum(marked(s, r) for s, r in zip(sem, se) if s['literal'])
ca = sum(marked(s, r) for s, r in zip(sem, se) if not s['literal'])
B = {'n': len(sem), 'n_literal': len(lit), 'n_idiomatic': len(fig), 'idiom_types': sorted({s['mwe'] for s in sem}),
     'finder_found': sum(found(s, r) for s, r in zip(sem, se)), 'false_alarms': fa, 'caught': ca,
     'false_alarm_rate': fa / max(1, len(lit)), 'figurative_recall': ca / max(1, len(fig)),
     # the same rows without the Title Case name rule (engine.looksLikeName), which was written after reading them
     'before_name_rule': {'false_alarms': sum(marked_raw(s, r) for s, r in zip(sem, se) if s['literal']),
                          'caught': sum(marked_raw(s, r) for s, r in zip(sem, se) if not s['literal'])}}
# every idiom the finder reported in the emails, for the hand check (text stays in data/, which is not published)
hits_out = [{'email': i, 'idiom': x['idiom'], 'p': round(x['p'], 4), 'marked': x['fig'],
             'snippet': emails[i][max(0, x['a'] - 60):x['b'] + 40].replace('\n', ' ')}
            for i, r in enumerate(em) for x in r if x['kind'] == 'idiom']
if 'OUT' not in os.environ:
    json.dump(hits_out, open(os.path.join(D, 'email_hits.json'), 'w'), indent=0, ensure_ascii=False)
# hand check of every email hit (email_hit_labels.json: one annotator, the AI coding assistant; labels only)
C = L = None
if os.path.exists(os.path.join(HERE, 'email_hit_labels.json')):
    L = json.load(open(os.path.join(HERE, 'email_hit_labels.json')))['labels']
    if not (len(L) == len(hits_out) and all(a['idiom'] == b['idiom'] and a['email'] == b['email'] for a, b in zip(hits_out, L))):
        L = None  # labels belong to another finder version
if L:
    for a, l in zip(hits_out, L): l['marked'] = a['marked']
    ok = [l for l in L if l['phrase_is_the_idiom']]; lf = [l for l in ok if l['figurative']]; ll = [l for l in ok if not l['figurative']]
    C = {'hits': len(L), 'phrase_correct': len(ok), 'finder_precision': len(ok) / len(L),
         'wrong_phrase_marked': sum(l['marked'] for l in L if not l['phrase_is_the_idiom']),
         'literal': len(ll), 'literal_marked': sum(l['marked'] for l in ll),
         'figurative': len(lf), 'figurative_marked': sum(l['marked'] for l in lf), 'all_marks': sum(l['marked'] for l in L),
         'emails_with_a_right_mark': len({l['email'] for l in lf if l['marked']}),
         'note': 'labels by one annotator (the AI coding assistant), not by people'}
    C['marks_that_are_right'] = C['figurative_marked'] / C['all_marks']; C['flag_everything_marks_right'] = len(lf) / len(L)
json.dump({'email': A, 'semeval_web': B, 'email_hand_check': C}, open(os.path.join(HERE, os.environ.get('OUT', 'result_outside.json')), 'w'), indent=1)
print(json.dumps(A)); print(json.dumps(B))
