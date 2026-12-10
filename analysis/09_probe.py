# -*- coding: utf-8 -*-
"""Score the example sentences quoted in the write-up with the real app engine in Chromium.
  python3 09_probe.py http://127.0.0.1:<port>/   → result_probe.json"""
import json, os, sys
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
S = ["The budget is still up in the air.", "The balloon floated up in the air.",
     "He spilled the beans about the merger.", "She spilled the beans all over the kitchen floor.",
     "At the end of the day, it's your call.", "I leave work at the end of the day.",
     "Can we touch base on Monday?", "The runner had to touch base before the throw.",
     "Please keep me in the loop.", "Don't drop the ball this time."]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); pg.goto(sys.argv[1].rstrip('/') + '/index.html')
    pg.wait_for_function("document.getElementById('status').textContent.startsWith('Ready')", timeout=180000)
    r = pg.evaluate("""async (S) => { const e = await import('./js/engine.js'); const out = {};
      for (const s of S) { const r = await e.analyze(s); out[s] = r.items.map(x => ({idiom: x.idiom, p: x.p, flagged: x.p >= r.threshold})); }
      return out; }""", S)
    b.close()
json.dump(r, open(os.path.join(HERE, 'result_probe.json'), 'w'), indent=1)
for s, v in r.items(): print(s, [(x['idiom'], round(100 * x['p']), x['flagged']) for x in v])
