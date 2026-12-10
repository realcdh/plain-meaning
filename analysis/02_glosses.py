# -*- coding: utf-8 -*-
"""Plain-meaning glosses for every MAGPIE idiom type from English Wiktionary (CC BY-SA 4.0), read through the
Kaikki.org machine-readable extract (one static JSONL file per headword).

Why Kaikki and not the Wiktionary API: (1) the Wikimedia APIs rate-limited this machine (HTTP 429, 2026-12-10);
(2) Kaikki keeps Wiktionary's sense tags, so the gloss can skip senses tagged "literally" and prefer the idiomatic
sense — the plain meaning a reader needs (e.g. "touch base": the baseball sense is tagged literally and is skipped).

Writes data/glosses.json {idiom: {gloss, url}}; keeps data/kaikki_cache.json so a re-run never re-downloads, and
refuses to overwrite a larger gloss file with a smaller one (D46).
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'data', 'glosses.json')
CACHE = os.path.join(HERE, 'data', 'kaikki_cache.json')
UA = 'Mozilla/5.0 (PlainMeaning hackathon research; student project)'
PREFER = {'idiomatic', 'figuratively', 'informal', 'colloquial'}


def url_for(word):
    a = word[0].lower() if word[0].isalpha() else word[0]
    b = word[:2].lower() if len(word) > 1 else word.lower()
    return 'https://kaikki.org/dictionary/English/meaning/%s/%s/%s.jsonl' % tuple(urllib.parse.quote(x) for x in (a, b, word))


def fetch(word):
    req = urllib.request.Request(url_for(word), headers={'User-Agent': UA})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return [json.loads(l) for l in r.read().decode('utf-8').splitlines() if l.strip()]
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return []
            if e.code in (429, 503):
                time.sleep(float(e.headers.get('Retry-After') or 0) or 5 * (attempt + 1)); continue
            return {'_error': str(e)}
        except Exception:
            time.sleep(3)
    return None


def pick(entries):
    """first non-literal sense, idiomatic-tagged senses first; skip 'alternative form/spelling of' senses"""
    cands = []
    for pos_i, e in enumerate(entries if isinstance(entries, list) else []):
        if e.get('lang_code', 'en') != 'en':
            continue
        for s_i, s in enumerate(e.get('senses', [])):
            tags = set(s.get('tags', []))
            g = re.sub(r';\s*\(more literally\).*$', '.', (s.get('glosses') or [''])[-1].strip())  # keep the figurative part only
            if not g or tags & {'literally', 'form-of', 'alt-of'} or g.lower().startswith(('alternative', 'misspelling')):
                continue
            cands.append((0 if tags & PREFER else 1, pos_i, s_i, g))
    return sorted(cands)[0][3] if cands else None


def main():
    types = sorted({json.loads(l)['idiom'] for l in open(os.path.join(HERE, 'data', 'MAGPIE_filtered_split_typebased.jsonl'))})
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    for k, t in enumerate(types):
        if t in cache:
            continue
        got = fetch(t)
        if got is None:
            continue
        cache[t] = got
        time.sleep(0.3)
        if k % 100 == 0:
            json.dump(cache, open(CACHE, 'w')); print(k, len(types), flush=True)
    json.dump(cache, open(CACHE, 'w'))
    # second pass: headwords Wiktionary files without the leading article or with another slot word
    for t in types:
        if pick(cache.get(t)) or ('alt:' + t) in cache:
            continue
        # Wiktionary 'alternative form of X' entries point at the headword that holds the meaning
        alts = [o['word'] for e in (cache.get(t) or []) if isinstance(e, dict) for sn in e.get('senses', [])
                for o in (sn.get('alt_of') or []) + (sn.get('form_of') or []) if o.get('word')]
        for art in ('a ', 'an ', 'the '):
            if t.lower().startswith(art):
                alts.append(t[len(art):])
        if "someone's" in t:
            alts.append(t.replace("someone's", "one's"))
        if "one's" in t and "someone's" not in t:
            alts.append(t.replace("one's", "someone's"))
        for a in alts:
            got = fetch(a); time.sleep(0.3)
            if got and pick(got):
                cache['alt:' + t] = {'headword': a, 'entries': got}; break
        else:
            cache['alt:' + t] = {'headword': None, 'entries': []}
    json.dump(cache, open(CACHE, 'w'))
    out = {}
    for t in types:
        alt = cache.get('alt:' + t) or {}
        g = pick(cache.get(t)) or pick(alt.get('entries'))
        if g and not pick(cache.get(t)):
            t_url = alt['headword']
        else:
            t_url = t
        if g:
            out[t] = {'gloss': g, 'url': 'https://en.wiktionary.org/wiki/' + urllib.parse.quote(t_url.replace(' ', '_'))}
    if os.path.exists(OUT) and len(json.load(open(OUT))) > len(out):
        sys.exit(f'refuse: new gloss set ({len(out)}) smaller than existing — D46')
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, indent=0)
    print('types', len(types), 'with gloss', len(out))


if __name__ == '__main__':
    main()
