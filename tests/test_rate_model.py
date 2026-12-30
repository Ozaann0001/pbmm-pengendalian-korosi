from datetime import date, timedelta

import numpy as np
from conftest import key

from pbmm.core import config, db
from pbmm.corrosion import rate_model

T0 = date(2024, 1, 1)


def series(a, n, years, noise=0.0, start=12.0, seed=0):
    rng = np.random.default_rng(seed)
    days = [T0 + timedelta(days=round(y * 365.25)) for y in years]
    return days, [start - a * y**n + rng.normal(0, noise) for y in years]


def cfg():
    return config.load("corrosion")["thickness"]


def test_rumus_korosi_dikenali_kembali():
    d, m = series(0.5, 0.7, [0, 1, 2, 3], noise=0.02)
    p = rate_model.thickness(rate_model.fit(d, m, cfg()), 5)
    assert p["low"] < 12 - 0.5 * 5**0.7 < p["high"]


def test_plat_tidak_pernah_menebal():
    f = rate_model.fit([T0, T0 + timedelta(days=200)], [10.0, 10.05], cfg())  # alat ukur membaca sedikit lebih tebal
    mids = [rate_model.thickness(f, y)["mid"] for y in (0, 1, 2, 5, 10)]
    assert mids == sorted(mids, reverse=True)


def test_hasil_ukur_mustahil_ditandai():
    assert not rate_model.fit([T0, T0 + timedelta(days=200)], [10.0, 14.0], cfg())["fits"]


def test_evaluasi_dengan_data_buatan():
    pts = [series(0.3 + 0.05 * i, 0.6, [0, 0.5, 1, 3], noise=0.05, seed=i) for i in range(12)]
    r = rate_model.evaluate(pts)
    assert r["status"] == "lolos" and r["error_mm"] < r["line_error_mm"]
    assert rate_model.evaluate(pts[:3])["status"] == "belum diuji"


def test_alur_pengukuran(web, monkeypatch):
    post = lambda **k: web.post("/api/corrosion/thickness", headers=key("mekanik"), json={"unit": "WL 82", "zone": 3, "point": "kiri 1", **k})  # noqa: E731
    today = db.today()
    first, later = str(today - timedelta(days=400)), str(today - timedelta(days=10))
    assert post(day=first, mm=10).status_code == 200
    get = lambda: web.get("/api/corrosion/thickness/WL-82", headers=key("spv")).json()["points"][0]  # noqa: E731
    assert get()["forecast"] is None and "pengukuran kedua" in get()["problem"]
    assert post(day=later, mm=9.6).status_code == 200
    r = get()
    assert r["point"] == "KIRI 1" and r["forecast"]["next_year"]["mid"] < r["forecast"]["today"]["mid"] and r["forecast"]["reaches_minimum"] is None
    changed = {**config.load("corrosion"), "thickness": {**cfg(), "minimum_mm": {3: 9.0}}}
    monkeypatch.setattr(config, "load", lambda _: changed)
    assert get()["forecast"]["reaches_minimum"] > str(today)
    assert post(day=later, mm=9.5, zone=4).status_code == 422
    assert post(day=str(today + timedelta(days=2)), mm=9).status_code == 422
    assert web.post("/api/corrosion/thickness", headers=key("spv"), json={}).status_code in (403, 422)
