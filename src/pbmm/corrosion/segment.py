"""Pakai model segmentasi korosi (ONNX) untuk menandai area cat rusak dan karat."""

import json
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

ort.disable_telemetry_events()  # jangan kirim data pemakaian ke luar jaringan perusahaan

MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)
COLORS = {"cat_rusak": (0, 215, 255), "karat_permukaan": (0, 120, 255), "karat_berat": (0, 0, 220)}  # BGR


def letterbox(img: np.ndarray, size: int) -> tuple[np.ndarray, tuple[int, int]]:
    """Kecilkan tanpa mengubah proporsi, sisanya diisi hitam. Mengembalikan ukuran foto di dalamnya."""
    h, w = img.shape[:2]
    s = size / max(h, w)
    nh, nw = max(1, round(h * s)), max(1, round(w * s))
    canvas = np.zeros((size, size, 3), np.uint8)
    canvas[:nh, :nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    return canvas, (nh, nw)


def to_tensor(bgr: np.ndarray) -> np.ndarray:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    return ((rgb - MEAN) / STD).transpose(2, 0, 1)


class Segmenter:
    def __init__(self, model: Path):
        self.meta = json.loads(model.with_suffix(".json").read_text(encoding="utf-8"))
        self.session = ort.InferenceSession(str(model), providers=ort.get_available_providers())

    @property
    def version(self) -> str:
        return self.meta["version"]

    def mask(self, img: np.ndarray) -> np.ndarray:
        canvas, (nh, nw) = letterbox(img, self.meta["image_size"])
        logits = self.session.run(None, {"image": to_tensor(canvas)[None]})[0][0]
        small = logits[:, :nh, :nw].argmax(0).astype(np.uint8)
        return cv2.resize(small, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)

    def area_pct(self, mask: np.ndarray) -> dict[str, float]:
        """Persen dari seluruh foto. Karena itu foto harus diambil dekat dan memenuhi bingkai."""
        return {c: round(float((mask == i).mean() * 100), 3) for i, c in enumerate(self.meta["classes"]) if i}

    def overlay(self, img: np.ndarray, mask: np.ndarray) -> np.ndarray:
        out = img.copy()
        for i, c in enumerate(self.meta["classes"]):
            if i and (hit := mask == i).any():
                out[hit] = (0.45 * out[hit] + 0.55 * np.array(COLORS[c])).astype(np.uint8)
        return out
