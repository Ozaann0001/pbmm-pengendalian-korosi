"""Cek kualitas foto sebelum dinilai. Foto yang ditolak diulang saat unit masih di tempat."""

import cv2
import numpy as np

from ..core import config


def decode(data: bytes) -> np.ndarray:
    try:
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:
        img = None
    if img is None:
        raise ValueError("File bukan foto yang bisa dibaca (pakai JPG atau PNG)")
    return img


def check(img: np.ndarray) -> dict:
    rules = config.load("corrosion")["photo_qc"]
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Ketajaman dihitung di ukuran yang sama supaya kamera beresolusi tinggi tidak diuntungkan.
    scale = 1024 / max(h, w)
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else gray
    sharp, bright = float(cv2.Laplacian(small, cv2.CV_64F).var()), float(gray.mean())
    problems = []
    if max(h, w) < rules["min_width"] or min(h, w) < rules["min_height"]:
        problems.append(f"Resolusi {w}x{h} terlalu kecil")
    if sharp < rules["min_sharpness"]:
        problems.append("Foto buram")
    if bright < rules["min_brightness"]:
        problems.append("Foto terlalu gelap")
    if bright > rules["max_brightness"]:
        problems.append("Foto terlalu terang")
    return {"ok": not problems, "problems": problems, "sharpness": round(sharp, 1), "brightness": round(bright, 1), "size": [w, h]}
