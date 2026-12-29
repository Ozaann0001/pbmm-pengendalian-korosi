"""Siapkan dataset segmentasi korosi: konversi label, pembagian data, dan data buatan untuk uji alur."""

import argparse
import csv
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

CLASSES = ["baik", "cat_rusak", "karat_permukaan", "karat_berat"]
# Warna mask dataset Virginia Tech (BGR): Good, Fair, Poor, Severe.
VT_COLORS = {(0, 0, 0): 0, (0, 0, 128): 1, (0, 128, 0): 2, (0, 128, 128): 3}


def labelme_to_mask(path: Path) -> np.ndarray:
    """Poligon labelme menjadi mask angka 0 sampai 3. Kerusakan yang lebih berat digambar paling akhir."""
    data = json.loads(path.read_text(encoding="utf-8"))
    mask = np.zeros((data["imageHeight"], data["imageWidth"]), np.uint8)
    shapes = []
    for sh in data["shapes"]:
        if sh["label"] not in CLASSES:
            raise ValueError(f"{path.name}: label '{sh['label']}' tidak dikenal. Pakai: {', '.join(CLASSES)}")
        if sh.get("shape_type", "polygon") != "polygon":
            raise ValueError(f"{path.name}: pakai bentuk polygon, bukan {sh['shape_type']}")
        shapes.append((CLASSES.index(sh["label"]), np.array(sh["points"], np.float32).round().astype(np.int32)))
    for cls, pts in sorted(shapes, key=lambda x: x[0]):
        cv2.fillPoly(mask, [pts], cls)
    return mask


def vt_to_mask(path: Path) -> np.ndarray:
    """Mask berwarna dataset Virginia Tech menjadi mask angka. Hanya untuk pretraining."""
    img = cv2.imread(str(path))
    mask = np.full(img.shape[:2], 255, np.uint8)
    for color, cls in VT_COLORS.items():
        mask[(img == np.array(color)).all(-1)] = cls
    if (mask == 255).any():
        raise ValueError(f"{path.name}: ada warna di luar daftar. Jangan memperkecil mask dengan interpolasi.")
    return mask


def split_by_unit(rows: list[dict], seed: int = 0, val: float = 0.15, test: float = 0.15) -> dict[str, list[dict]]:
    """Bagi per unit, bukan per foto. Unit di data uji tidak pernah dilihat model saat latihan."""
    groups = defaultdict(list)
    for r in rows:
        groups[r["unit"]].append(r)
    if len(groups) < 3:
        raise ValueError("Butuh foto dari minimal 3 unit supaya data latih, validasi, dan uji terpisah")
    units = sorted(groups)
    random.Random(seed).shuffle(units)
    out = {"Test": [], "Val": [], "Train": []}
    n = len(rows)
    for u in units:
        if len(out["Test"]) < test * n:
            out["Test"] += groups[u]
        elif len(out["Val"]) < val * n:
            out["Val"] += groups[u]
        else:
            out["Train"] += groups[u]
    if not all(out.values()):
        raise ValueError("Ada bagian data yang kosong. Tambah foto dari unit lain.")
    return out


def build(manifest: Path, out: Path, seed: int = 0) -> dict[str, int]:
    """manifest.csv berisi kolom image, label, unit. Path relatif terhadap lokasi manifest."""
    with open(manifest, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    counts = {}
    for part, items in split_by_unit(rows, seed).items():
        for r in items:
            src, label = manifest.parent / r["image"], manifest.parent / r["label"]
            mask = labelme_to_mask(label)
            img = cv2.imread(str(src))
            if img is None or img.shape[:2] != mask.shape:
                raise ValueError(f"{src.name}: foto tidak terbaca atau ukurannya berbeda dari label")
            name = f"{r['unit']}_{src.stem}"
            for sub in ("Images", "Masks"):
                (out / part / sub).mkdir(parents=True, exist_ok=True)
            shutil.copy(src, out / part / "Images" / f"{name}{src.suffix.lower()}")
            cv2.imwrite(str(out / part / "Masks" / f"{name}.png"), mask)
        counts[part] = len(items)
    return counts


def from_vt(images: Path, masks: Path, out: Path, seed: int = 0) -> dict[str, int]:
    """Dataset publik Virginia Tech. Nama file foto dan mask harus sama. Dibagi 80, 10, 10."""
    files = sorted(p for p in images.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    if len(files) < 10:
        raise ValueError(f"Hanya ada {len(files)} foto di {images}")
    random.Random(seed).shuffle(files)
    n = len(files) // 10
    parts = {"Test": files[:n], "Val": files[n:2 * n], "Train": files[2 * n:]}
    for part, items in parts.items():
        for sub in ("Images", "Masks"):
            (out / part / sub).mkdir(parents=True, exist_ok=True)
        for src in items:
            mask = vt_to_mask(masks / f"{src.stem}.png")
            shutil.copy(src, out / part / "Images" / src.name)
            cv2.imwrite(str(out / part / "Masks" / f"{src.stem}.png"), mask)
    return {k: len(v) for k, v in parts.items()}


def _blob(rng: np.random.Generator, size: int, coverage: float, scale: float) -> np.ndarray:
    noise = cv2.GaussianBlur(rng.normal(size=(size, size)).astype(np.float32), (0, 0), scale)
    spot = np.zeros((size, size), np.float32)
    cv2.circle(spot, tuple(int(v) for v in rng.integers(size // 6, size - size // 6, 2)), int(size * rng.uniform(0.15, 0.4)), 1, -1)
    field = noise / noise.std() + 1.5 * cv2.GaussianBlur(spot, (0, 0), size / 12)
    return field > np.quantile(field, 1 - coverage)


def synthetic(out: Path, n: int = 120, size: int = 256, seed: int = 0) -> None:
    """Gambar buatan untuk menguji alur latihan. Tidak boleh dipakai untuk menilai unit."""
    rng = np.random.default_rng(seed)
    paints = [(20, 170, 235), (30, 190, 245), (170, 110, 40), (60, 60, 65)]  # kuning, biru, abu, dalam BGR
    for i in range(n):
        part = "Train" if i < n * 0.7 else "Val" if i < n * 0.85 else "Test"
        img = np.full((size, size, 3), paints[int(rng.integers(len(paints)))], np.float32)
        ramp = np.linspace(rng.uniform(0.6, 1), rng.uniform(0.8, 1.2), size)[None, :, None]
        img *= ramp
        mask = np.zeros((size, size), np.uint8)
        for cls, color in ((1, (125, 130, 135)), (2, (45, 95, 170)), (3, (25, 40, 75))):
            if rng.random() < 0.55:
                hit = _blob(rng, size, rng.uniform(0.02, 0.2), rng.uniform(4, 14))
                tone = np.array(color) * rng.uniform(0.8, 1.2) + rng.normal(0, 14, (size, size, 1))
                img = np.where(hit[..., None], tone, img)
                mask[hit] = cls
        img = np.clip(img + rng.normal(0, 6, img.shape), 0, 255).astype(np.uint8)
        for sub, arr, ext in (("Images", img, "jpg"), ("Masks", mask, "png")):
            folder = out / part / sub
            folder.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(folder / f"syn_{i:04d}.{ext}"), arr)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Siapkan data latih segmentasi korosi")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("build", help="ubah label LabelMe menjadi mask, lalu bagi per unit")
    c.add_argument("--manifest", type=Path, required=True)
    c.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("vt", help="siapkan dataset publik Virginia Tech untuk latihan awal")
    c.add_argument("--images", type=Path, required=True)
    c.add_argument("--masks", type=Path, required=True)
    c.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("synthetic", help="gambar buatan untuk uji alur")
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--n", type=int, default=120)
    c.add_argument("--size", type=int, default=256)
    a = p.parse_args(argv)
    if a.cmd == "build":
        print(build(a.manifest, a.out))
    elif a.cmd == "vt":
        print(from_vt(a.images, a.masks, a.out))
    else:
        synthetic(a.out, a.n, a.size)


if __name__ == "__main__":
    main()
