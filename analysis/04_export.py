# -*- coding: utf-8 -*-
"""Export what the web app needs:
  proto/data/model.json    logistic-regression weights for [span, sent, span-alone] (1,152 + bias), threshold
                           (dev-chosen, figurative recall >= 0.95), trained on the MAGPIE random-split TRAIN part
  proto/data/idioms.json   the 1,738 idiom types + Wiktionary plain-meaning gloss + source URL
  proto/data/results.json  the measured tables the Method page shows (from result_experiment.json + matcher recall)
  proto/test/parity.json   150 held-out test sentences with the Python probability, for the in-browser parity check
"""
import importlib.util, json, os
import numpy as np
from sklearn.linear_model import LogisticRegression

HERE = os.path.dirname(os.path.abspath(__file__))
PROTO = os.environ.get('PROTO', os.path.join(HERE, '..', 'proto'))
spec = importlib.util.spec_from_file_location('e03', os.path.join(HERE, '03_experiment.py'))
e03 = importlib.util.module_from_spec(spec); spec.loader.exec_module(e03)

res = json.load(open(os.path.join(HERE, 'result_experiment.json')))
rnd = [r for r in res['runs'] if r['split'] == 'random'][0]
KIND = 'span+sent+shift'
C, thr = rnd['models'][KIND]['C'], rnd['models'][KIND]['threshold']

d = dict(np.load(os.path.join(HERE, 'data', 'feats_random.npz')))
alone, _ = e03.alone_vectors(d['idiom'].tolist())
X = e03.feats(d, KIND, alone); y = d['label']; sp = d['split']
clf = LogisticRegression(C=C, max_iter=3000, class_weight='balanced').fit(X[sp == 'training'], y[sp == 'training'])
p_test = clf.predict_proba(X[sp == 'test'])[:, 1]
assert abs(float(((p_test >= thr).astype(int) == y[sp == 'test']).mean()) - rnd['models'][KIND]['accuracy']) < 1e-9

json.dump({'kind': KIND, 'dims': int(X.shape[1]), 'C': C, 'threshold': round(thr, 6),
           'w': [round(float(v), 6) for v in clf.coef_[0]], 'b': round(float(clf.intercept_[0]), 6),
           'trained_on': 'MAGPIE filtered, random split, training part (n=%d)' % int((sp == 'training').sum()),
           'encoder': 'Xenova/all-MiniLM-L6-v2 onnx/model_quantized.onnx'},
          open(os.path.join(PROTO, 'data', 'model.json'), 'w'))

gl = json.load(open(os.path.join(HERE, 'data', 'glosses.json')))
types = sorted(set(d['idiom'].tolist()))
json.dump([{'idiom': t, **({'gloss': gl[t]['gloss'], 'url': gl[t]['url']} if t in gl else {})} for t in types],
          open(os.path.join(PROTO, 'data', 'idioms.json'), 'w'), ensure_ascii=False)

mr = json.load(open(os.path.join(HERE, 'result_matcher_recall.json')))
yt = y[sp == 'test']
strict = e03.metrics(yt, (p_test >= 0.5).astype(int))
strict['false_alarm_ci95'] = e03.cluster_ci(yt, (p_test >= 0.5).astype(int), d['idiom'][sp == 'test'], 'false_alarm_rate')
json.dump({'experiment': res, 'strict_0_5_random_test': strict, 'matcher': {'n': mr['n'], 'recall': mr['recall']},
           'glosses': {'types': len(types), 'with_gloss': sum(t in gl for t in types)},
           'matcher_v1': {'recall': json.load(open(os.path.join(HERE, 'result_matcher_recall_v1.json')))['recall'],
                          'email_hits': json.load(open(os.path.join(HERE, 'result_outside_matcher_v1.json')))['email']['idiom_hits']},
           'agreement': json.load(open(os.path.join(HERE, 'result_agreement.json'))) if os.path.exists(os.path.join(HERE, 'result_agreement.json')) else None,
           'outside': json.load(open(os.path.join(HERE, 'result_outside.json'))) if os.path.exists(os.path.join(HERE, 'result_outside.json')) else None},
          open(os.path.join(PROTO, 'data', 'results.json'), 'w'), indent=1)

# parity sample: 150 random test rows (sentence, idiom char span, python probability)
rows = {json.loads(l)['id']: json.loads(l) for l in open(os.path.join(HERE, 'data', 'MAGPIE_filtered_split_random.jsonl'))}
te_idx = np.where(sp == 'test')[0]
rng = np.random.default_rng(11); pick = rng.choice(len(te_idx), 150, replace=False)
par = []
for k in pick:
    i = te_idx[k]; r = rows[int(d['id'][i])]
    a = min(o[0] for o in r['offsets']); b = max(o[1] for o in r['offsets'])
    par.append({'id': int(d['id'][i]), 'sentence': r['context'][2], 'a': a, 'b': b, 'idiom': r['idiom'],
                'label': int(y[i]), 'p_python': round(float(p_test[k]), 6)})
os.makedirs(os.path.join(PROTO, 'test'), exist_ok=True)
json.dump(par, open(os.path.join(PROTO, 'test', 'parity.json'), 'w'), ensure_ascii=False)
print('exported', KIND, 'C', C, 'thr', round(thr, 4), 'glosses', sum(t in gl for t in types), '/', len(types))
