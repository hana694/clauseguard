# ClauseGuard

Finds potentially unfair clauses in English Terms of Service with a fine-tuned Legal-BERT model.

Live app: https://clauseguarddd.streamlit.app

![The app](docs/app.png)

## Contents

| Path | What it is |
| --- | --- |
| `streamlit_app.py`, `clauseguard/` | The app: interface, text splitting, model, SQL storage |
| `model/` | Fine-tuned Legal-BERT small, 8-bit ONNX (35 MB) |
| `ClauseGuard.ipynb` | Training notebook with its real outputs (Tesla T4) |
| `results/` | All scores and figures |
| `demo_files/` | Four fictional contracts and a demo guide |
| `tests/` | Unit tests |

## Retrain

Open `ClauseGuard.ipynb` in Google Colab, choose a T4 GPU, run `!pip install onnx onnxruntime onnxscript peft`, then run all cells. It takes about 75 minutes.

## Run the app

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

It uses a local SQLite file. Set `DATABASE_URL` to use PostgreSQL. Tests: `pip install pytest`, then `python -m pytest`.

## Results on the test split (macro-F1 over 8 unfair types)

| System | Macro-F1 |
| --- | --- |
| Legal-BERT before fine-tuning | 0.698 |
| TF-IDF + SVM | 0.751 |
| Legal-BERT base, fine-tuned (mean of 3 seeds) | 0.792 |
| Deployed small 8-bit model | 0.765 |

The lead over the SVM is not statistically certain (95% interval: -0.011 to 0.094).

## Licences

Dataset: `coastalcph/lex_glue` (`unfair_tos`), CC BY 4.0 according to its metadata. Base models: `nlpaueb/legal-bert-*`, CC BY-SA 4.0; the fine-tuned weights keep that licence.

This is a student project, not legal advice.
