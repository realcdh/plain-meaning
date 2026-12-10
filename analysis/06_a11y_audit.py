# -*- coding: utf-8 -*-
"""Accessibility and privacy audit of the built app in a real browser (Playwright Chromium).

  python3 06_a11y_audit.py http://127.0.0.1:<port>/ <axe.min.js>

1. axe-core (WCAG 2.0/2.1/2.2 A + AA rules) on: the start page, results in Writing and Reading mode, under each of the
   five colour themes, and on the Method page — violations counted per rule.
2. Keyboard only: from page load, Tab to the example button, press Enter, Tab to the first "Keep as is" button and
   press Space — no mouse.
3. Reflow: 320 px wide viewport at the largest text size — no horizontal scrolling.
4. Privacy: every network request made while loading and checking the example is to the page's own origin.
Writes result_a11y.json.
"""
import json, os, sys, time
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
BASE, AXE = sys.argv[1].rstrip('/') + '/', sys.argv[2]
TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']


def axe(pg):
    pg.add_script_tag(path=AXE)
    r = pg.evaluate("async (tags) => await axe.run(document, {runOnly: {type: 'tag', values: tags}})", TAGS)
    return [{'id': v['id'], 'impact': v['impact'], 'nodes': len(v['nodes'])} for v in r['violations']], len(r['passes'])


def ready(pg):
    pg.wait_for_function("document.getElementById('status').textContent.startsWith('Ready')", timeout=180000)


out = {'axe': [], 'keyboard': None, 'reflow': None, 'requests': None}
origin = urlparse(BASE).netloc
with sync_playwright() as p:
    b = p.chromium.launch()
    # 4. privacy + 1. axe on start page and results
    ctx = b.new_context(viewport={'width': 1280, 'height': 900}); pg = ctx.new_page()
    reqs = []
    pg.on('request', lambda r: reqs.append(r.url))
    pg.goto(BASE + 'index.html'); ready(pg)
    v, n = axe(pg); out['axe'].append({'page': 'start', 'theme': 'auto', 'violations': v, 'passes': n})
    for theme in ('light', 'dark', 'contrast', 'calm'):
        pg.select_option('#theme', theme)
        for m in ('write', 'read'):
            pg.check(f'input[value={m}]')
            pg.click('#ex-work' if m == 'write' else '#ex-school'); pg.wait_for_selector('#results:not([hidden])'); time.sleep(0.4)
            pg.evaluate("document.getElementById('lit-box').open = true")
            v, n = axe(pg); out['axe'].append({'page': f'results-{m}', 'theme': theme, 'violations': v, 'passes': n})
    out['requests'] = {'total': len(reqs), 'other_origin': [u for u in reqs if urlparse(u).netloc != origin]}
    pg.goto(BASE + 'method.html'); time.sleep(1.0)
    v, n = axe(pg); out['axe'].append({'page': 'method', 'theme': 'auto', 'violations': v, 'passes': n})
    ctx.close()

    # 2. keyboard only
    ctx = b.new_context(viewport={'width': 1280, 'height': 900}); pg = ctx.new_page()
    pg.goto(BASE + 'index.html'); ready(pg)
    steps = 0; reached = None
    for steps in range(1, 40):
        pg.keyboard.press('Tab')
        if pg.evaluate("document.activeElement.id") == 'ex-work':
            reached = steps; break
    pg.keyboard.press('Enter'); pg.wait_for_selector('#results:not([hidden])'); time.sleep(0.4)
    kept = False
    for k in range(60):
        pg.keyboard.press('Tab')
        if pg.evaluate("document.activeElement.textContent") == 'Keep as is':
            pg.keyboard.press('Space'); time.sleep(0.2)
            kept = pg.evaluate("document.querySelectorAll('mark.kept').length") == 1
            break
    skip_first = None
    pg.goto(BASE + 'index.html'); pg.keyboard.press('Tab'); skip_first = pg.evaluate("document.activeElement.className") == 'skip'
    out['keyboard'] = {'tabs_to_example_button': reached, 'results_by_enter': True, 'keep_by_space': kept, 'skip_link_first': skip_first}
    ctx.close()

    # 3. reflow at 320 px with the largest text size
    ctx = b.new_context(viewport={'width': 320, 'height': 800}); pg = ctx.new_page()
    pg.goto(BASE + 'index.html'); ready(pg)
    for _ in range(6):
        pg.click('[data-size="1"]')
    pg.click('#ex-work'); pg.wait_for_selector('#results:not([hidden])'); time.sleep(0.4)
    sw, cw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    out['reflow'] = {'viewport': 320, 'text_scale': pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--scale')").strip(),
                     'scrollWidth': sw, 'clientWidth': cw, 'horizontal_scroll': sw > cw}
    ctx.close(); b.close()

tot = sum(x['nodes'] for a in out['axe'] for x in a['violations'])
out['summary'] = {'axe_runs': len(out['axe']), 'violation_nodes_total': tot,
                  'rules_violated': sorted({x['id'] for a in out['axe'] for x in a['violations']})}
json.dump(out, open(os.path.join(HERE, 'result_a11y.json'), 'w'), indent=1)
print(json.dumps(out['summary']), json.dumps(out['keyboard']), json.dumps(out['reflow']), json.dumps(out['requests']))
for a in out['axe']:
    if a['violations']:
        print(a['page'], a['theme'], a['violations'])
