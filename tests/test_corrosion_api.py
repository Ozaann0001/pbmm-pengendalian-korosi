import json
from datetime import timedelta

import pytest
from conftest import key
from test_corrosion import GOOD, jpg, photo

from pbmm.core import db


def test_corrosion_flow(web):
    form = {"unit": "WL 82", "zone": 3, "taken": "2026-12-01"}
    up = web.post("/api/corrosion/inspections", headers=key("mekanik"), data=form, files={"photo": ("a.jpg", jpg(photo()))})
    assert up.status_code == 200, up.text
    row = up.json()["id"]
    assert web.post(f"/api/corrosion/inspections/{row}/verify", headers=key("mekanik"), json={"score": 3}).status_code == 403
    assert web.post(f"/api/corrosion/inspections/{row}/verify", headers=key("foreman"), json={"score": 9}).status_code == 422
    assert web.post(f"/api/corrosion/inspections/{row}/verify", headers=key("foreman"), json={"score": 3}).status_code == 200
    assert web.get(f"/api/images/photo/{row}", headers=key("mekanik")).headers["content-type"] == "image/jpeg"
    web.post("/api/rules/run", headers=key("planner"))
    alert = next(a for a in web.get("/api/alerts", headers=key("planner")).json() if a["rule"] == "score_3")
    assert web.post(f"/api/alerts/{alert['id']}", headers=key("planner"), json={"status": "closed"}).status_code == 422
    assert web.post(f"/api/alerts/{alert['id']}", headers=key("planner"), json={"status": "closed", "note": "MO dibuat"}).status_code == 200
    r = web.post("/api/corrosion/coatings", headers=key("foreman"), json={"unit": "WL-82", "zone": 3, "mo_no": "1", "done": "2026-12-10", **GOOD})
    assert r.json()["passed"]


def test_bad_photo_is_explained(web):
    r = web.post("/api/corrosion/inspections", headers=key("mekanik"), data={"unit": "WL-82", "zone": 1, "taken": "2026-12-01"},
                 files={"photo": ("a.jpg", b"xx")})
    assert r.status_code == 422 and "bukan foto" in r.json()["detail"]


def test_views(web):
    for path in ("corrosion/config", "corrosion/inspections", "corrosion/coatings", "units"):
        assert web.get(f"/api/{path}", headers=key("spv")).status_code == 200


def test_history_keeps_older_photos(web):
    for n, taken in enumerate(("2026-11-01", "2026-12-01")):
        form = {"unit": "WL-82", "zone": 2, "taken": taken}
        r = web.post("/api/corrosion/inspections", headers=key("mekanik"), data=form, files={"photo": (f"{n}.jpg", jpg(photo()) + bytes([n]))})
        assert r.status_code == 200, r.text
    rows = web.get("/api/corrosion/history/WL-82", headers=key("spv")).json()
    assert [r["taken"] for r in rows] == ["2026-12-01", "2026-11-01"]
    assert len(web.get("/api/corrosion/inspections", headers=key("spv")).json()) == 1
    assert web.get("/api/corrosion/config", headers=key("spv")).json()["coating"]["primer_dry_hours"] == 18


@pytest.mark.parametrize("bad", ['"dft_um": [-5]', '"dft_um": [NaN]', '"plate_temp_c": Infinity', f'"done": "{db.today() + timedelta(days=2)}"'])
def test_impossible_coating_values_are_refused(web, bad):
    body = json.dumps({"unit": "WL-82", "zone": 3, "mo_no": "1", "done": "2026-12-10", **GOOD})[:-1] + f", {bad}}}"
    r = web.post("/api/corrosion/coatings", headers={**key("foreman"), "Content-Type": "application/json"}, content=body)
    assert r.status_code == 422
    assert web.get("/api/corrosion/coatings", headers=key("foreman")).json() == []
