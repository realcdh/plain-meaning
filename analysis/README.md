# Analysis — how every number on the Method page was made

Python 3.11+, `pip install onnxruntime tokenizers numpy scikit-learn playwright` (`playwright install chromium` for 05–07).

1. Put the MAGPIE corpus (https://github.com/hslh/magpie-corpus, CC BY 4.0) files `MAGPIE_filtered_split_random.jsonl` and `MAGPIE_filtered_split_typebased.jsonl` in `analysis/data/`.
2. Run from this folder, with `PROTO=..` so the scripts find the app's model and write the app's data files:

```
PROTO=.. python3 01_features.py     # contextual features, one sentence at a time (matches the browser)
python3 02_glosses.py               # plain meanings from Wiktionary via kaikki.org (cached)
python3 03_experiment.py            # two splits, two baselines, threshold on dev, cluster-bootstrap CIs
PROTO=.. python3 04_export.py       # data/model.json, data/idioms.json, data/results.json, test/parity.json
(cd .. && python3 -m http.server 8000) &
python3 05_parity.py http://127.0.0.1:8000/      # browser vs Python on 150 test sentences
python3 06_a11y_audit.py http://127.0.0.1:8000/ axe.min.js   # axe.min.js from the axe-core npm package; keyboard, 320 px reflow, requests
python3 07_screens.py http://127.0.0.1:8000/ shots           # screenshots + timing
```

The `result_*.json` files here are the outputs used in the write-up.
