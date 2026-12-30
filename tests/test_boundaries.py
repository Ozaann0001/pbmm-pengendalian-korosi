"""Nilai tepat di batas aturan. Kesalahan < dan <= tidak terlihat dari nilai yang jauh dari batas."""

from datetime import date, timedelta

import numpy as np
import pytest
from test_corrosion import GOOD, jpg, photo

from pbmm.core import config, db
from pbmm.corrosion import photo_qc, score, service


@pytest.fixture
def qc(monkeypatch):
    rules = config.load("corrosion")["coating_qc"]
    for k, v in {"max_rh_pct": 85, "dft_min_um": 150, "dft_max_um": 250}.items():
        monkeypatch.setitem(rules, k, v)


@pytest.mark.parametrize("key,ok,bad", [
    ("plate_temp_c", 10, 9.9), ("plate_temp_c", 40, 40.1), ("salt_mg_m2", 20, 20.1), ("rh_pct", 85, 85.1), ("primer_dry_hours", 18, 17.9),
    ("dft_um", [150] * 5, [149] + [200] * 4), ("dft_um", [250] * 5, [251] + [200] * 4),
])
def test_coating_limit_itself_passes(qc, key, ok, bad):
    assert score.coating_qc(GOOD | {key: ok}) == []
    assert len(score.coating_qc(GOOD | {key: bad})) == 1


@pytest.mark.parametrize("level,problem", [(45, None), (44, "Foto terlalu gelap"), (215, None), (216, "Foto terlalu terang")])
def test_brightness_limits(level, problem):
    found = photo_qc.check(np.full((960, 1280, 3), level, np.uint8))["problems"]
    assert [p for p in found if "terlalu" in p] == ([problem] if problem else [])


@pytest.mark.parametrize("size,ok", [((1280, 720), True), ((1279, 720), False), ((1280, 719), False), ((720, 1280), True)])
def test_smallest_accepted_photo(size, ok):
    assert photo_qc.check(photo(size=size))["ok"] is ok


def test_photo_from_today_is_accepted_and_tomorrow_is_not(s):
    now = db.today()
    assert service.save_photo(s, "WL-82", 1, now, None, jpg(photo(1))).id
    with pytest.raises(ValueError, match="masa depan"):
        service.save_photo(s, "WL-82", 1, now + timedelta(days=1), None, jpg(photo(2)))


def test_score_two_needs_action_until_coated(s, today):
    day = date(2026, 12, 1)
    service.verify(service.save_photo(s, "WL-82", 3, day, None, jpg(photo())), 2, "Foreman A", None)
    found = service.findings(s, today)
    assert [f.rule for f in found] == ["score_2"] and "Frame dan bracket" in found[0].message
    service.save_coating(s, "WL-82", 3, "MO-1", day, GOOD)  # selesai di hari yang sama dengan foto
    assert service.findings(s, today) == []


def test_score_one_needs_no_order(s, today):
    service.verify(service.save_photo(s, "WL-82", 3, date(2026, 12, 1), None, jpg(photo())), 1, "Foreman A", None)
    assert service.findings(s, today) == []
