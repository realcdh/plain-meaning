# -*- coding: utf-8 -*-
"""Second, blind annotation of the 185 email hits (email_hit_labels_annotator2.json, an AI agent that never saw the
first labels) against the first (email_hit_labels.json). Each hit gets one of three classes: not the idiom / literal /
figurative. Writes result_agreement.json: Cohen's kappa, and the email numbers on hits both annotators agree on."""
import json, os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
A = json.load(open(os.path.join(HERE, 'email_hit_labels.json')))['labels']
B = json.load(open(os.path.join(HERE, 'email_hit_labels_annotator2.json')))['labels']
assert len(A) == len(B) == 185 and all(b['hit'] == k for k, b in enumerate(B))
cls = lambda l: 'not' if not l['phrase_is_the_idiom'] else ('fig' if l['figurative'] else 'lit')
ca, cb = [cls(a) for a in A], [cls(b) for b in B]
n = len(ca); po = sum(x == y for x, y in zip(ca, cb)) / n
fa, fb = Counter(ca), Counter(cb); pe = sum(fa[k] * fb[k] for k in fa) / n ** 2
agree = [k for k in range(n) if ca[k] == cb[k]]
marked = [a['marked'] for a in A]
fig_ag = [k for k in agree if ca[k] == 'fig']; lit_ag = [k for k in agree if ca[k] == 'lit']; not_ag = [k for k in agree if ca[k] == 'not']
m_ag = [k for k in agree if marked[k]]
r = {'n': n, 'raw_agreement': po, 'kappa': (po - pe) / (1 - pe), 'annotator1': dict(fa), 'annotator2': dict(fb),
     'agreed': len(agree),
     'on_agreed': {'figurative': len(fig_ag), 'figurative_marked': sum(marked[k] for k in fig_ag),
                   'literal': len(lit_ag), 'literal_marked': sum(marked[k] for k in lit_ag),
                   'not_the_idiom': len(not_ag), 'not_the_idiom_marked': sum(marked[k] for k in not_ag),
                   'marks': len(m_ag), 'marks_that_are_right': sum(ca[k] == 'fig' for k in m_ag) / max(1, len(m_ag))},
     'annotator2_marks_right': sum(cb[k] == 'fig' and marked[k] for k in range(n)) / sum(marked)}
json.dump(r, open(os.path.join(HERE, 'result_agreement.json'), 'w'), indent=1)
print(json.dumps(r, indent=1))
