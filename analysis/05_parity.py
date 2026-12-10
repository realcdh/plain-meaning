# -*- coding: utf-8 -*-
"""Browser = Python check: open proto/test/parity.html in Chromium (the real app engine + WebAssembly runtime),
score 150 held-out MAGPIE test sentences and compare with the Python probabilities exported by 04_export.py.
  python3 05_parity.py http://127.0.0.1:<port>/   → result_parity.json"""
import json, os, sys
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
base = sys.argv[1].rstrip('/') + '/'
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); ext = []
    pg.on('request', lambda r: ext.append(r.url) if not r.url.startswith(base) else None)
    pg.goto(base + 'test/parity.html')
    pg.wait_for_function("document.getElementById('state').textContent==='done'", timeout=300000)
    res = json.loads(pg.inner_text('#out')); res['other_origin_requests'] = ext
    per = pg.evaluate('window.__per')
    d = sorted(abs(x['p_js'] - x['p_py']) for x in per); res['median_abs_diff'] = d[len(d) // 2]; res['n_over_0_01'] = sum(x > 0.01 for x in d)
    b.close()
json.dump(res, open(os.path.join(HERE, 'result_parity.json'), 'w'), indent=1)
print(json.dumps(res))
