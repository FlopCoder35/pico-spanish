"""Semantic retrieval uses a real local neural encoder. Only optional extra tips call Gemini."""

import json
import logging
from functools import lru_cache
from threading import Lock

import requests
from django.conf import settings
from django.core.cache import cache

from .course import normalize

PHRASES = json.loads(
    (settings.BASE_DIR / "course/phrases.json").read_text(encoding="utf-8")
)
log = logging.getLogger(__name__)
inference_lock = Lock()


class Encoder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        base = settings.BASE_DIR / "weights"
        self.tokenizer = Tokenizer.from_file(str(base / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=64)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.model = ort.InferenceSession(
            str(base / "model_quantized.onnx"),
            options,
            providers=["CPUExecutionProvider"],
        )
        self.index = self.embed([row[0] for row in PHRASES])

    def embed(self, texts):
        import numpy as np

        tokens = self.tokenizer.encode_batch(texts)
        mask = np.array([t.attention_mask for t in tokens], dtype=np.int64)
        inputs = {
            "input_ids": np.array([t.ids for t in tokens], dtype=np.int64),
            "attention_mask": mask,
            "token_type_ids": np.zeros_like(mask),
        }
        output = self.model.run(None, inputs)[0]
        pooled = (output * mask[..., None]).sum(axis=1) / mask.sum(
            axis=1, keepdims=True
        )
        return pooled / np.linalg.norm(pooled, axis=1, keepdims=True)


@lru_cache(maxsize=1)
def encoder():
    return Encoder()


def search(query):
    try:
        with inference_lock:
            model = encoder()
            scores = model.index @ model.embed([query])[0]
        source = "MiniLM"
        threshold = 0.28
    except Exception:
        # Keep the phrasebook usable if the host lacks the ONNX binary or model.
        log.exception("MiniLM unavailable. Check fetch_model and the CPU runtime.")
        words = set(normalize(query).split()) - {
            "a",
            "the",
            "is",
            "how",
            "to",
            "can",
            "do",
            "i",
            "ask",
            "my",
            "for",
            "in",
            "me",
        }
        scores = [len(words & set(normalize(row[0]).split())) for row in PHRASES]
        threshold = 1
        source = "Keyword search"
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    rows = [
        {"es": es, "en": en, "note": tip}
        for i in order[:3]
        if scores[i] >= threshold
        for _, es, en, tip in [PHRASES[i]]
    ]
    return {"source": source, "results": rows}


def explain(q, answer):
    fallback = {"source": "Course note", "text": q["note"]}
    if not settings.GEMINI_API_KEY:
        return fallback
    # Do not send the user's free text, account data or profile to the provider.
    choice = (
        answer
        if answer in q.get("options", []) and q["kind"] != "build"
        else "typed or assembled response"
    )
    key = f"tip:{q['id']}:{choice.replace(' ', '_')}"
    if saved := cache.get(key):
        return saved
    prompt = (
        "Give a beginner one short English explanation and a different Spanish example with translation. "
        "Use at most 55 words and plain text. Explain any difference from a supplied choice. "
        f"Exercise: {q['prompt']}. Solution: {q['answer']}. Response: {choice}. Hint: {q['note']}"
    )
    try:
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent",
            headers={"x-goog-api-key": settings.GEMINI_API_KEY},
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=(3, 8),
        )
        response.raise_for_status()
        parts = response.json()["candidates"][0]["content"]["parts"]
        text = " ".join(p["text"] for p in parts if not p.get("thought")).strip()
        if text:
            tip = {"source": "Gemini", "text": text[:650]}
            cache.set(key, tip, 86400)
            return tip
    except (
        requests.RequestException,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        AttributeError,
    ):
        log.warning("Gemini unavailable. Serving course note.")
    return fallback
