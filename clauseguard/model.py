"""Inference with the fine-tuned, 8-bit ONNX model. PyTorch is not needed here."""
import json
import re
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

MODEL_DIR = Path(__file__).resolve().parent.parent / "model"


def match_corpus(text: str) -> str:
    """The training corpus writes "won't" as "wo n't" and "cannot" as "can not"; do the same here."""
    return re.sub(r"\b([Cc])annot\b", r"\1an not", re.sub(r"(?<=[A-Za-z])n't\b", " n't", text))


class ClauseModel:
    def __init__(self, folder: Path = MODEL_DIR):
        cfg = json.loads((folder / "config_app.json").read_text())
        self.labels, self.thresholds = cfg["labels"], np.array(cfg["thresholds"])
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(cfg["max_len"])
        self.tokenizer.no_padding()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        self.session = ort.InferenceSession(str(folder / "model_int8.onnx"), opts, providers=["CPUExecutionProvider"])

    def probabilities(self, sentences: list[str]) -> np.ndarray:
        """One sentence at a time: with 8-bit weights, batching would let sentences affect each other's scores."""
        out = np.zeros((len(sentences), len(self.labels)))
        for i, s in enumerate(sentences):
            enc = self.tokenizer.encode(match_corpus(s))
            feed = {"input_ids": np.array([enc.ids], dtype=np.int64), "attention_mask": np.array([enc.attention_mask], dtype=np.int64)}
            out[i] = 1 / (1 + np.exp(-self.session.run(None, feed)[0][0]))
        return out

    def analyse(self, sentences: list[str]) -> list[dict]:
        """One entry per flagged sentence: position, text and its labels with probabilities."""
        found = []
        for i, p in enumerate(self.probabilities(sentences)):
            hits = [(self.labels[k], float(p[k])) for k in np.flatnonzero(p >= self.thresholds)]
            if hits:
                found.append({"position": i, "text": sentences[i], "labels": sorted(hits, key=lambda h: -h[1])})
        return found
