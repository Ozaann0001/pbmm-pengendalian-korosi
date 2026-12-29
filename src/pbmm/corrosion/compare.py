"""Pilih model segmentasi dari hasil uji pada foto yang sama.

    python -m pbmm.corrosion.compare models/deeplab.json models/unet.json
"""

import argparse
import json
from pathlib import Path


def rank(metas: list[dict]) -> list[dict]:
    """Terbaik lebih dulu, menurut F1 karat_berat, lalu F1 rata-rata kerusakan."""
    if len({m["data_uji"] for m in metas}) != 1 or len({m["data_source"] for m in metas}) != 1:
        raise ValueError("Model diuji dengan foto yang berbeda, jadi nilainya tidak bisa dibandingkan")
    rows = [
        {
            "model": m["version"], "data_source": m["data_source"], "f1_karat_berat": (m["uji"]["per_kelas"]["karat_berat"] or {}).get("f1"),
            "f1_kerusakan": m["uji"]["f1_kerusakan"],
        }
        for m in metas
    ]
    return sorted(rows, key=lambda r: (r["f1_karat_berat"] or 0, r["f1_kerusakan"]), reverse=True)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("meta", type=Path, nargs="+", help="file .json di samping model .onnx")
    rows = rank([json.loads(f.read_text(encoding="utf-8")) for f in p.parse_args(argv).meta])
    print(json.dumps(rows, indent=2, ensure_ascii=False))
    if rows[0]["data_source"] == "sintetis":
        print("Hasil dari gambar buatan. Ulangi dengan foto PBMM sebelum memilih model.")


if __name__ == "__main__":
    main()
