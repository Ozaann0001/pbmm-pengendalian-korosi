import json
import os
import subprocess
import sys
from datetime import date

import cv2
import numpy as np
import pytest

from pbmm.corrosion import dataset, photo_qc, score, service


def photo(seed=0, size=(1280, 960), value=130):
    noise = np.random.default_rng(seed).integers(-60, 60, (size[1], size[0], 3))
    return np.clip(value + noise, 0, 255).astype(np.uint8)


def jpg(img):
    return cv2.imencode(".jpg", img)[1].tobytes()


def test_photo_qc():
    good = photo()
    assert photo_qc.check(good)["ok"]
    assert photo_qc.check(cv2.GaussianBlur(good, (0, 0), 25))["problems"] == ["Foto buram"]
    assert "Foto terlalu gelap" in photo_qc.check(good // 8)["problems"]
    assert "Resolusi" in photo_qc.check(cv2.resize(good, (640, 480)))["problems"][0]
    with pytest.raises(ValueError):
        photo_qc.decode(b"bukan foto")


@pytest.mark.parametrize("area,expected", [
    ({}, 0), ({"cat_rusak": 0.49}, 0), ({"cat_rusak": 0.5}, 2), ({"cat_rusak": 30, "karat_permukaan": 0.6}, 3), ({"karat_berat": 0.5}, 4),
])
def test_suggested_score(area, expected):
    assert score.suggest(area) == expected


GOOD = {"plate_temp_c": 30, "salt_mg_m2": 10, "rh_pct": 70, "primer_dry_hours": 18, "bubbles": False, "dft_um": [200] * 5, "after_photo": "a.jpg"}


def test_coating_qc():
    assert score.coating_qc(GOOD) == []
    bad = score.coating_qc(GOOD | {"plate_temp_c": 41, "salt_mg_m2": 21, "bubbles": True, "dft_um": [200] * 4})
    assert len(bad) == 4
    assert len(score.coating_qc({})) == 7  # yang kosong tidak pernah dianggap lolos


def test_agreement():
    r = score.agreement([0, 1, 2, 3, 4, 0, 1, 2, 3, 4], [0, 1, 2, 3, 4, 0, 1, 2, 4, 3])
    assert r["sama_persis"] == 0.8 and r["lolos"] and 0.9 < r["weighted_kappa"] < 1


def test_inspection_flow(s, today):
    with pytest.raises(ValueError, match="Ulangi foto"):
        service.save_photo(s, "WL-82", 3, today, None, jpg(photo(value=5)))
    row = service.save_photo(s, "WL-82", 3, date(2026, 12, 1), 4200, jpg(photo()))
    with pytest.raises(ValueError, match="sudah dipakai"):
        service.save_photo(s, "DZ-91", 1, date(2026, 12, 1), None, jpg(photo()))
    assert [f.rule for f in service.findings(s, today)] == ["verify"]
    service.verify(row, 3, "Foreman A", None)
    assert [(f.rule, f.pic) for f in service.findings(s, today)] == [("score_3", "Planner")]
    service.save_coating(s, "WL-82", 3, "MO-1", date(2026, 12, 10), {})
    assert {f.rule for f in service.findings(s, today)} == {"score_3", "coating_qc"}
    service.save_coating(s, "WL-82", 3, "MO-1", date(2026, 12, 11), GOOD)
    assert service.findings(s, today) == []


def test_labelme_mask_and_split(tmp_path):
    rows = ["image,label,unit"]
    for i in range(12):
        img = np.zeros((40, 60, 3), np.uint8)
        cv2.imwrite(str(tmp_path / f"{i}.png"), img)
        box = [[10, 10], [30, 10], [30, 30], [10, 30]]
        (tmp_path / f"{i}.json").write_text(json.dumps({
            "imageHeight": 40, "imageWidth": 60,
            "shapes": [{"label": "karat_berat", "points": box}, {"label": "cat_rusak", "points": [[0, 0], [40, 0], [40, 39], [0, 39]]}],
        }))
        rows.append(f"{i}.png,{i}.json,U{i // 2}")
    (tmp_path / "m.csv").write_text("\n".join(rows))
    mask = dataset.labelme_to_mask(tmp_path / "0.json")
    assert mask[20, 20] == 3 and mask[2, 2] == 1 and mask[39, 59] == 0
    assert sum(dataset.build(tmp_path / "m.csv", tmp_path / "out").values()) == 12
    parts = [{p.name.split("_")[0] for p in (tmp_path / "out" / k / "Images").iterdir()} for k in ("Train", "Val", "Test")]
    assert not (parts[0] & parts[1] or parts[0] & parts[2] or parts[1] & parts[2])


def test_vt_mask_rejects_interpolated_colors(tmp_path):
    img = np.zeros((4, 4, 3), np.uint8)
    img[0, 0] = (0, 128, 128)
    cv2.imwrite(str(tmp_path / "a.png"), img)
    assert dataset.vt_to_mask(tmp_path / "a.png")[0, 0] == 3
    img[1, 1] = (0, 60, 60)
    cv2.imwrite(str(tmp_path / "b.png"), img)
    with pytest.raises(ValueError):
        dataset.vt_to_mask(tmp_path / "b.png")


def test_synthetic_model_is_never_used_on_real_units(tmp_path, monkeypatch):
    class Fake:
        meta = {"data_source": "sintetis"}

    (tmp_path / "m.onnx").write_bytes(b"x")
    monkeypatch.setenv("PBMM_CORROSION_MODEL", str(tmp_path / "m.onnx"))
    monkeypatch.setattr(service, "_segmenter", lambda *_: Fake())
    assert service.segmenter() is None
    Fake.meta = {"data_source": "pbmm"}
    assert service.segmenter() is not None


def test_public_dataset_split(tmp_path):
    for sub in ("i", "m"):
        (tmp_path / sub).mkdir()
    for n in range(20):
        cv2.imwrite(str(tmp_path / "i" / f"{n}.jpeg"), np.zeros((8, 8, 3), np.uint8))
        cv2.imwrite(str(tmp_path / "m" / f"{n}.png"), np.zeros((8, 8, 3), np.uint8))
    assert dataset.from_vt(tmp_path / "i", tmp_path / "m", tmp_path / "o") == {"Test": 2, "Val": 2, "Train": 16}


def test_gambar_raksasa_ditolak():
    """Dijalankan terpisah karena batas piksel dibaca saat OpenCV pertama di-import."""
    code = """
import struct, zlib
from pbmm.corrosion import photo_qc
def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
head = struct.pack(">IIBBBBB", 11000, 11000, 8, 0, 0, 0, 0)  # 121 megapiksel, filenya hanya sekitar 120 KB
png = bytes([137]) + b"PNG" + bytes([13, 10, 26, 10]) + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(bytes(11001 * 11000))) + chunk(b"IEND", b"")
try:
    photo_qc.decode(png)
except ValueError as e:
    print(e)
"""
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": "src"})
    assert "bukan foto" in r.stdout
