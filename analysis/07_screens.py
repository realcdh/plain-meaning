# -*- coding: utf-8 -*-
"""Gallery screenshots of the real app (Playwright, 1200x800 CSS px at 1.5x = 1800x1200, 3:2) + timing.
  python3 07_screens.py http://127.0.0.1:<port>/ <out dir>
gallery_1 Writing mode, work email · gallery_2 Reading mode, school notice with inline meanings ·
gallery_3 Method page measured table · gallery_4 high-contrast theme, large text, literal fold open ·
thumbnail = cover/cover.html with the real marked text (two probe sentences) and the measured false-alarm rate. Writes result_screens.json (check time per example, ms)."""
import json, os, sys, time
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
base, out = sys.argv[1].rstrip('/') + '/', sys.argv[2]
os.makedirs(out, exist_ok=True)
res = {}


def ready(pg):
    pg.wait_for_function("document.getElementById('status').textContent.startsWith('Ready')", timeout=180000)


def ms(pg):
    import re
    m = re.search(r'in (\d+) ms', pg.inner_text('#summary')); return int(m.group(1)) if m else None


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1350, 'height': 900}, device_scale_factor=4 / 3, color_scheme='light')
    pg = ctx.new_page(); pg.goto(base + 'index.html'); ready(pg)
    # warm-up run (first inference compiles WebAssembly), then the timed run
    pg.click('#ex-work'); pg.wait_for_selector('#results:not([hidden])'); time.sleep(0.3)
    pg.click('#ex-work'); time.sleep(0.6); res['work_ms'] = ms(pg)
    pg.evaluate("document.getElementById('rendered').scrollIntoView({block:'start'}); window.scrollBy(0,-90)")
    time.sleep(0.3); pg.screenshot(path=os.path.join(out, 'gallery_1.png'))
    pg.evaluate("window.scrollTo(0,0)"); time.sleep(0.2)
    pg.click('#ex-school'); time.sleep(0.8); res['school_ms'] = ms(pg)
    pg.evaluate("document.getElementById('res-h').scrollIntoView({block:'start'}); window.scrollBy(0,-20)")
    time.sleep(0.3); pg.screenshot(path=os.path.join(out, 'gallery_2.png'))
    pg.goto(base + 'method.html'); time.sleep(1.2)
    pg.evaluate("document.getElementById('tables').scrollIntoView({block:'start'}); window.scrollBy(0,-70)")
    time.sleep(0.3); pg.screenshot(path=os.path.join(out, 'gallery_3.png'))
    # accessibility settings view
    pg.goto(base + 'index.html'); ready(pg)
    pg.select_option('#theme', 'contrast'); pg.click('[data-size="1"]'); pg.click('[data-size="1"]'); pg.check('#spacing')
    pg.click('#ex-work'); pg.wait_for_selector('#results:not([hidden])'); time.sleep(0.5)
    pg.evaluate("document.getElementById('lit-box').open = true; window.scrollTo(0, 0)")
    time.sleep(0.3); pg.screenshot(path=os.path.join(out, 'gallery_4.png'))
    # reset stored settings for later runs
    pg.evaluate("localStorage.clear()")
    ctx.close()
    ctx = b.new_context(viewport={'width': 1200, 'height': 800}, device_scale_factor=1.5, color_scheme='light')  # thumbnail
    pg = ctx.new_page(); pg.goto(base + 'index.html'); ready(pg)
    pg.set_viewport_size({'width': 640, 'height': 800}); pg.click('[data-size="1"]'); pg.click('[data-size="1"]'); pg.click('[data-size="1"]')
    pg.fill('#text', 'The budget is still up in the air.\nThe balloon floated up in the air.')
    pg.click('#check'); pg.wait_for_selector('#results:not([hidden])'); time.sleep(0.6)
    pg.locator('#rendered').screenshot(path=os.path.join(HERE, 'cover', 'rendered.png'))
    probe = json.load(open(os.path.join(HERE, 'result_probe.json')))
    pr = lambda s: round(100 * probe[s][0]['p'])
    fa = json.load(open(os.path.join(os.environ.get('PROTO', os.path.join(HERE, '..', 'proto')), 'data', 'results.json')))
    fa = next(r for r in fa['experiment']['runs'] if r['split'] == 'random')['models']['span+sent+shift']['false_alarm_rate']
    pg.goto('file://' + os.path.join(HERE, 'cover', 'cover.html'))
    pg.evaluate('''([fa, p1, p2]) => { document.getElementById('img').src = 'rendered.png';
      document.getElementById('fa').textContent = fa; document.getElementById('p1').textContent = 'figurative ' + p1 + ' %';
      document.getElementById('p2').textContent = 'literal, ' + p2 + ' % figurative'; }''',
      [f'{100 * fa:.1f} %', pr('The budget is still up in the air.'), pr('The balloon floated up in the air.')])
    pg.set_viewport_size({'width': 1200, 'height': 800}); time.sleep(0.5); pg.screenshot(path=os.path.join(out, 'thumbnail.png'))
    pg.goto(base + 'index.html'); pg.evaluate("localStorage.clear()")
    b.close()
json.dump(res, open(os.path.join(HERE, 'result_screens.json'), 'w'), indent=1)
print(res)
