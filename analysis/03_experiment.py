# -*- coding: utf-8 -*-
"""Core-claim experiment (O337 ③): can a small in-browser model tell a figurative use of a known idiom from a literal
use better than (B1) flag-every-dictionary-hit and (B2) per-idiom majority label — on idioms it never saw (type split)
and on the random split?

Features come from 01_features.py (same quantized ONNX MiniLM as the web app). Classifier = logistic regression
(weights exported to the app by 04_export.py). Threshold chosen on DEV for figurative recall >= TARGET, then frozen
and applied once to TEST. 95 % CIs by cluster bootstrap over idiom types (1,000 resamples).
Writes result_experiment.json.
"""
import json, os, sys
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TARGET = 0.95          # keep >= 95 % of figurative uses flagged (writer still sees almost every idiom)
SEED = 7
rng = np.random.default_rng(SEED)


def alone_vectors(idioms):
    import importlib.util
    spec = importlib.util.spec_from_file_location('f01', os.path.join(HERE, '01_features.py'))
    f01 = importlib.util.module_from_spec(spec); spec.loader.exec_module(f01)
    uniq = sorted(set(idioms))
    vecs = {}
    for i in range(0, len(uniq), f01.BATCH):
        chunk = uniq[i:i + f01.BATCH]
        sp, _, _ = f01.encode_batch([(t, 0, len(t)) for t in chunk])
        vecs.update(dict(zip(chunk, sp)))
    return np.stack([vecs[t] for t in idioms]), vecs


def feats(d, kind, alone):
    if kind == 'span':
        return d['span']
    if kind == 'span+sent':
        return np.hstack([d['span'], d['sent']])
    if kind == 'span+sent+shift':
        return np.hstack([d['span'], d['sent'], d['span'] - alone])
    raise ValueError(kind)


def metrics(y, flag):
    """y: 1 figurative, 0 literal. flag: 1 = app underlines it as figurative."""
    fig = y == 1; lit = y == 0
    return {
        'n': int(len(y)), 'n_literal': int(lit.sum()),
        'accuracy': float((flag == y).mean()),
        'literal_f1': float(f1_score(y, flag, pos_label=0, zero_division=0)),
        'figurative_recall': float(flag[fig].mean()),
        'false_alarm_rate': float(flag[lit].mean()),   # literal uses wrongly underlined
    }


def cluster_ci(y, flag, groups, key, B=1000):
    types = np.unique(groups); idx = {t: np.where(groups == t)[0] for t in types}
    vals = []
    for _ in range(B):
        pick = rng.choice(types, len(types), replace=True)
        ii = np.concatenate([idx[t] for t in pick])
        if (y[ii] == 0).sum() == 0:
            continue
        vals.append(metrics(y[ii], flag[ii])[key])
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def run(tag):
    d = dict(np.load(os.path.join(HERE, 'data', f'feats_{tag}.npz')))
    sp = d['split']; y = d['label']; idi = d['idiom']
    alone, _ = alone_vectors(idi.tolist())
    tr, dv, te = sp == 'training', sp == 'development', sp == 'test'
    out = {'split': tag, 'sizes': {k: int(m.sum()) for k, m in (('train', tr), ('dev', dv), ('test', te))},
           'test_literal_share': float((y[te] == 0).mean()), 'models': {}, 'baselines': {}}

    # B1 — every dictionary hit is underlined
    out['baselines']['B1_flag_every_hit'] = metrics(y[te], np.ones(te.sum(), int))
    # B2 — per-idiom majority label from TRAIN (unseen idiom → figurative, the global majority)
    maj = {}
    for t in np.unique(idi[tr]):
        maj[t] = int(y[tr][idi[tr] == t].mean() >= 0.5)
    b2 = np.array([maj.get(t, 1) for t in idi[te]])
    out['baselines']['B2_per_idiom_majority'] = metrics(y[te], b2)
    out['baselines']['B2_unseen_test_idioms'] = int(sum(t not in maj for t in np.unique(idi[te])))

    for kind in ('span', 'span+sent', 'span+sent+shift'):
        X = feats(d, kind, alone)
        best = None
        for C in (0.03, 0.1, 0.3, 1.0, 3.0):
            clf = LogisticRegression(C=C, max_iter=3000, class_weight='balanced')
            clf.fit(X[tr], y[tr])
            p = clf.predict_proba(X[dv])[:, 1]
            # threshold: largest t with dev figurative recall >= TARGET
            ts = np.sort(p[y[dv] == 1])
            thr = float(ts[int(np.floor((1 - TARGET) * len(ts)))])
            fa = float((p[y[dv] == 0] >= thr).mean())
            if best is None or fa < best[2]:
                best = (C, thr, fa, clf)
        C, thr, fa_dev, clf = best
        pt = clf.predict_proba(X[te])[:, 1]
        flag = (pt >= thr).astype(int)
        m = metrics(y[te], flag)
        m.update({'C': C, 'threshold': thr, 'dev_false_alarm': fa_dev,
                  'false_alarm_ci95': cluster_ci(y[te], flag, idi[te], 'false_alarm_rate'),
                  'figurative_recall_ci95': cluster_ci(y[te], flag, idi[te], 'figurative_recall'),
                  'accuracy_at_0.5': float(((pt >= 0.5).astype(int) == y[te]).mean())})
        out['models'][kind] = m
        print(tag, kind, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()}), flush=True)
    for k, v in out['baselines'].items():
        print(tag, k, v, flush=True)
    return out


if __name__ == '__main__':
    res = {'target_figurative_recall': TARGET, 'seed': SEED, 'model': 'Xenova/all-MiniLM-L6-v2 (onnx/model_quantized.onnx)',
           'data': 'MAGPIE filtered (Haagsma et al., LREC 2020), CC BY 4.0', 'runs': [run('type'), run('random')]}
    json.dump(res, open(os.path.join(HERE, 'result_experiment.json'), 'w'), indent=1)
    print('written result_experiment.json')
