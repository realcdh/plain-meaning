# -*- coding: utf-8 -*-
"""Encode every MAGPIE (filtered) instance with the SAME quantized ONNX MiniLM the web app ships.

Outputs data/feats_<split>.npz with, per instance:
  span  — mean of the contextual token vectors over the idiom's own tokens (the words at `offsets`)
  sent  — mean-pooled sentence vector (all tokens), L2-normalised (what transformers.js 'mean'+'normalize' gives)
  meta  — id, idiom, label (1 = idiomatic/figurative, 0 = literal), split
Run: python3 01_features.py   (≈ 48k sentences, Mac CPU)
"""
import json, os, sys, time
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(os.environ.get('PROTO', os.path.join(HERE, '..', 'proto')), 'models', 'Xenova', 'all-MiniLM-L6-v2')
MAXLEN = 256
BATCH = 1   # dynamic quantization scales over the whole batch tensor (padding included): batch 1 = what the browser computes

tok = Tokenizer.from_file(os.path.join(MODEL, 'tokenizer.json'))
tok.no_padding(); tok.no_truncation()
_so = ort.SessionOptions()
# ENABLE_ALL adds CPU-only quantized-kernel fusions whose numbers differ from ONNX Runtime Web (max |Δh| 0.25);
# BASIC matches the browser to 3e-6 (checked on test/vec.html) — so Python and the app compute the same features
_so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
sess = ort.InferenceSession(os.path.join(MODEL, 'onnx', 'model_quantized.onnx'), _so, providers=['CPUExecutionProvider'])
INPUTS = [i.name for i in sess.get_inputs()]


def encode_batch(items):
    """items: list of (sentence, span_char_start, span_char_end). Returns span, sent arrays."""
    encs = [tok.encode(s) for s, _, _ in items]
    L = min(MAXLEN, max(len(e.ids) for e in encs))
    ids = np.zeros((len(items), L), np.int64); att = np.zeros_like(ids); typ = np.zeros_like(ids)
    spans = []
    for k, (e, (s, a, b)) in enumerate(zip(encs, items)):
        n = min(L, len(e.ids))
        ids[k, :n] = e.ids[:n]; att[k, :n] = 1
        pos = [j for j, (o0, o1) in enumerate(e.offsets[:n]) if e.special_tokens_mask[j] == 0 and o0 < b and o1 > a]
        spans.append(pos)
    feed = {'input_ids': ids, 'attention_mask': att}
    if 'token_type_ids' in INPUTS:
        feed['token_type_ids'] = typ
    h = sess.run(None, feed)[0]  # (B, L, 384)
    m = att[..., None].astype(np.float32)
    sent = (h * m).sum(1) / m.sum(1)
    sent = sent / np.linalg.norm(sent, axis=1, keepdims=True)
    span = np.stack([h[k, p].mean(0) if p else np.zeros(h.shape[2], np.float32) for k, p in enumerate(spans)])
    return span.astype(np.float32), sent.astype(np.float32), [len(p) for p in spans]


def run(fname, tag):
    rows = [json.loads(l) for l in open(os.path.join(HERE, 'data', fname))]
    items, meta = [], []
    for r in rows:
        s = r['context'][2]
        a = min(o[0] for o in r['offsets']); b = max(o[1] for o in r['offsets'])
        items.append((s, a, b))
        meta.append((r['id'], r['idiom'], 1 if r['label'] == 'i' else 0, r['split'], r['genre'], a, b))
    t0 = time.time(); SP, SE, NT = [], [], []
    order = np.argsort([len(s) for s, _, _ in items])  # length-sorted batches
    for i in range(0, len(items), BATCH):
        idx = order[i:i + BATCH]
        sp, se, nt = encode_batch([items[j] for j in idx])
        SP.append((idx, sp)); SE.append((idx, se)); NT.append((idx, nt))
        if i % 6400 < BATCH:
            print(tag, i, len(items), f'{time.time() - t0:.0f}s', flush=True)
    span = np.zeros((len(items), 384), np.float32); sent = np.zeros_like(span); ntok = np.zeros(len(items), int)
    for (idx, sp), (_, se), (_, nt) in zip(SP, SE, NT):
        span[idx] = sp; sent[idx] = se; ntok[idx] = nt
    np.savez_compressed(os.path.join(HERE, 'data', f'feats_{tag}.npz'), span=span, sent=sent, ntok=ntok,
                        id=np.array([m[0] for m in meta]), idiom=np.array([m[1] for m in meta]),
                        label=np.array([m[2] for m in meta]), split=np.array([m[3] for m in meta]),
                        genre=np.array([m[4] for m in meta]))
    print(tag, 'done', len(items), f'{time.time() - t0:.0f}s', 'empty spans', int((ntok == 0).sum()), flush=True)


if __name__ == '__main__':
    run('MAGPIE_filtered_split_typebased.jsonl', 'type')
    # the random-split file holds the same instances (same ids, same sentences) with another split column
    rnd = {}
    for l in open(os.path.join(HERE, 'data', 'MAGPIE_filtered_split_random.jsonl')):
        r = json.loads(l); rnd[r['id']] = r['split']
    d = dict(np.load(os.path.join(HERE, 'data', 'feats_type.npz')))
    assert set(rnd) == set(d['id'].tolist()), 'random/type files hold different instances'
    d['split'] = np.array([rnd[i] for i in d['id'].tolist()])
    np.savez_compressed(os.path.join(HERE, 'data', 'feats_random.npz'), **d)
    print('random split mapped', len(rnd))
