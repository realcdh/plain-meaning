# Plain Meaning

Paste a message. Plain Meaning marks the English idioms that this sentence uses figuratively ("touch base", "up in the air"), shows a plain meaning from Wiktionary, and lets you keep or change each one. It also marks time words with no date ("soon", "ASAP"). Writing mode helps the sender; Reading mode adds the meanings inline for the receiver.

Everything runs in your browser. The text, the model and the idiom list never leave the page — no account, no server, no tracking.

**Try it:** https://realcdh.github.io/plain-meaning/ · **How it was measured:** [method.html](method.html)

## How it works

1. A rule-based finder spots 1,738 known idioms from the MAGPIE corpus, including inflected and split forms.
2. A quantized sentence encoder (all-MiniLM-L6-v2, ONNX, 23 MB) reads the sentence with transformers.js.
3. A logistic regression on three vectors — the idiom's words in context, the whole sentence, and the shift from the idiom read alone — gives the probability that the use is figurative.
4. The threshold keeps about 95 % of figurative uses on the development set; a stricter setting (0.5) is in the settings panel.

The measured results (held-out test sets, two splits, two baselines, confidence intervals) are on the Method page and in `data/results.json`.

## Run locally

Any static file server works:

```
python3 -m http.server 8000
# open http://localhost:8000/
```

`test/parity.html` re-scores 150 held-out sentences in the browser and compares them with the Python scores in `test/parity.json`.

## Accessibility

Light, dark, high-contrast and low-contrast colours (or follow the device), adjustable text size and spacing, a plainer font option, 44 px buttons, no motion, a skip link and full keyboard use. Checked with axe-core (WCAG 2.0–2.2 A/AA rules), at 320 px width, and keyboard-only.

## Credits and licences

- Code: MIT (see `LICENSE`).
- Idiom list and labels: MAGPIE corpus, Haagsma, Bos & Nissim, LREC 2020 — CC BY 4.0.
- Plain meanings: English Wiktionary (via the Kaikki.org extract) — CC BY-SA 4.0; `data/idioms.json` is shared under CC BY-SA 4.0.
- Model: sentence-transformers/all-MiniLM-L6-v2, ONNX export by Xenova — Apache-2.0.
- Runtime: transformers.js (Apache-2.0), ONNX Runtime Web (MIT).
- Evaluation only, not included: AESLC (Zhang & Tetreault, ACL 2019; Enron emails) and SemEval-2022 Task 2 data (Tayyar Madabushi et al.). `analysis/` holds our labels and results, not their text.
- An AI coding assistant (Claude) helped write the code.

This tool marks phrases that many readers have to guess at. It says nothing about how any one person reads, and the writer always decides.
