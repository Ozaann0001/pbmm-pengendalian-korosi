"""Physics-informed model untuk laju korosi: tebal = tebal awal - A x waktu^n.

Rumusnya mengunci bentuk hasil: plat tidak pernah menebal, dan laju tidak pernah naik terhadap waktu.
Nilai A, n, dan tebal awal dipelajari dari pengukuran ultrasonic di titik yang sama. Perkiraan awal A
memakai rentang ISO 9223, lalu digeser oleh hasil semua titik di armada. Hasilnya rentang, bukan satu angka.
"""

from collections import defaultdict
from datetime import date, timedelta

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import config
from .tables import ThicknessReading

DRAWS = 20000
POOL = 5  # perkiraan awal dianggap setara 5 titik ukur


def _prior(cfg: dict) -> tuple[float, float]:
    lo, hi = np.log(np.array(cfg["first_year_um"]) / 1000)
    return (lo + hi) / 2, (hi - lo) / 2 / 1.645  # rentang ISO memuat 90% perkiraan awal


def fit(days: list[date], mm: list[float], cfg: dict, mu: float | None = None, seed: int = 0) -> dict:
    """Sampel A, n, dan tebal awal beserta bobotnya."""
    base, sd = _prior(cfg)
    rng = np.random.default_rng(seed)
    err = cfg["gauge_error_mm"]
    t = np.array([(d - days[0]).days / 365.25 for d in days])
    ln_a = rng.normal(base if mu is None else mu, sd, DRAWS)
    n = rng.uniform(*cfg["exponent"], DRAWS)
    start = rng.normal(mm[0], err, DRAWS)  # pengukuran pertama sudah terpakai di sini
    pred = start[:, None] - np.exp(ln_a)[:, None] * t[None, 1:] ** n[:, None]
    ll = -0.5 * (((np.array(mm[1:]) - pred) / err) ** 2).sum(1)
    w = np.exp(ll - ll.max())
    w /= w.sum()
    return {"ln_a": ln_a, "n": n, "start": start, "w": w, "effective": 1 / (w**2).sum(), "fits": bool(ll.max() > -4.5 * len(t[1:]))}


def _quantile(x: np.ndarray, w: np.ndarray, q: float) -> float:
    i = np.argsort(x)
    return float(x[i][min(np.searchsorted(np.cumsum(w[i]), q), len(x) - 1)])


def thickness(f: dict, years: float) -> dict:
    x = f["start"] - np.exp(f["ln_a"]) * max(years, 0) ** f["n"]
    return {"low": _quantile(x, f["w"], 0.1), "mid": _quantile(x, f["w"], 0.5), "high": _quantile(x, f["w"], 0.9)}


def _means(series: list[tuple[list[date], list[float]]], cfg: dict) -> list[float | None]:
    """ln A tiap titik, atau None kalau hasil ukurnya tidak masuk akal."""
    fits = [fit(d, m, cfg) for d, m in series]
    return [float((f["ln_a"] * f["w"]).sum()) if f["fits"] else None for f in fits]


def _pooled(means: list[float | None], cfg: dict) -> float:
    """Rata-rata ln A armada. Titik baru belajar dari titik lain di lingkungan yang sama."""
    known = [m for m in means if m is not None]
    return (_prior(cfg)[0] * POOL + sum(known)) / (POOL + len(known))


def usable(days: list[date], cfg: dict) -> bool:
    return len(days) >= 2 and (days[-1] - days[0]).days >= cfg["min_days_between"]


def evaluate(series: list[tuple[list[date], list[float]]]) -> dict:
    """Tebak pengukuran terakhir dari pengukuran sebelumnya. Pembandingnya garis lurus dari dua ujung data."""
    cfg = config.load("corrosion")["thickness"]
    ready = [(d, m) for d, m in series if len(d) >= 3 and usable(d[:-1], cfg)]
    if len(ready) < cfg["min_test_points"]:
        return {"status": "belum diuji", "points": len(ready), "need": cfg["min_test_points"]}
    model, line, inside = [], [], 0
    means = _means([(d[:-1], m[:-1]) for d, m in ready], cfg)
    for i, (d, m) in enumerate(ready):
        f = fit(d[:-1], m[:-1], cfg, _pooled(means[:i] + means[i + 1 :], cfg))
        p = thickness(f, (d[-1] - d[0]).days / 365.25)
        slope = (m[-2] - m[0]) / (d[-2] - d[0]).days
        model.append(abs(p["mid"] - m[-1]))
        line.append(abs(m[-2] + slope * (d[-1] - d[-2]).days - m[-1]))
        inside += p["low"] - cfg["gauge_error_mm"] <= m[-1] <= p["high"] + cfg["gauge_error_mm"]
    a, b = float(np.mean(model)), float(np.mean(line))
    return {"status": "lolos" if a < b else "tidak lolos", "points": len(ready), "error_mm": round(a, 3), "line_error_mm": round(b, 3), "inside": inside}


def forecast(s: Session, unit: str, today: date) -> dict:
    """Pengukuran dan perkiraan untuk semua titik satu unit."""
    cfg = config.load("corrosion")["thickness"]
    points = defaultdict(list)
    for r in s.scalars(select(ThicknessReading).order_by(ThicknessReading.day, ThicknessReading.id)):
        points[(r.unit, r.zone, r.point)].append(r)
    series = {k: ([r.day for r in v], [r.mm for r in v]) for k, v in points.items()}
    mine = {k: v for k, v in series.items() if k[0] == unit}
    mu = _pooled(_means([v for k, v in series.items() if k[0] != unit and usable(v[0], cfg)], cfg), cfg) if mine else None
    out = []
    for (_, zone, point), (days, mm) in mine.items():
        row = {"zone": zone, "point": point, "readings": [{"day": d, "mm": m} for d, m in zip(days, mm, strict=True)], "forecast": None, "problem": None}
        out.append(row)
        if not usable(days, cfg):
            row["problem"] = f"Perkiraan dihitung setelah ada pengukuran kedua, minimal {cfg['min_days_between']} hari sesudah yang pertama."
            continue
        f = fit(days, mm, cfg, mu)
        if not f["fits"] or f["effective"] < 100:
            row["problem"] = "Hasil ukur tidak cocok dengan rumus korosi. Cek ulang titik dan alat ukurnya."
            continue
        now = (today - days[0]).days / 365.25
        a, b = thickness(f, now), thickness(f, now + 1)
        limit = (cfg["minimum_mm"] or {}).get(zone)
        row["forecast"] = {"today": a, "next_year": b, "loss_per_year": a["mid"] - b["mid"], "minimum_mm": limit, "reaches_minimum": None}
        if limit is not None:
            # Tanggal memakai batas bawah rentang, supaya pengecekan tidak terlambat.
            for month in range(0, 121):
                if thickness(f, now + month / 12)["low"] <= limit:
                    row["forecast"]["reaches_minimum"] = today + timedelta(days=round(month * 30.44))
                    break
    return {"points": out, "test": evaluate(list(series.values())), "zones": cfg["zones"]}
