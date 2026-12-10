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

Outside-domain checks (round 2):

```
python3 09_probe.py http://127.0.0.1:8000/          # 10 contrast sentences, result_probe.json
python3 10_outside.py http://127.0.0.1:8000/        # needs analysis/data/outside/: aeslc_train.parquet (https://huggingface.co/datasets/Yale-LILY/aeslc, train split)
                                                    # and the SemEval-2022 Task 2 csvs (train_zero_shot, train_one_shot, dev, dev_gold) from
                                                    # https://github.com/H-TayyarMadabushi/SemEval_2022_Task2-idiomaticity (used for evaluation only, not included here)
python3 11_agreement.py                             # agreement of the two label sets, result_agreement.json
```

`email_hit_labels.json` (first annotator, the AI coding assistant, who saw the model's marks) and `email_hit_labels_annotator2.json`
(a second AI agent that saw neither) hold labels only, no email text. `result_*_v1.json` were made with the earlier, looser phrase finder.
