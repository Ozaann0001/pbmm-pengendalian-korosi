"""API korosi: foto inspeksi, corrosion score, dan quality check coating."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..api.auth import User, current_user, need
from ..api.deps import get_session, image_file, row_dict, unit_code
from ..core import config
from . import rate_model, score, service
from .tables import CoatingJob, CorrosionInspection, ThicknessReading

MAX_PHOTO = 25 * 1024 * 1024
router = APIRouter()


@router.get("/api/corrosion/config")
def corrosion_config(_: User = Depends(current_user)) -> dict:
    c = config.load("corrosion")
    return {"zones": c["zones"], "scores": c["scores"], "coating": c["coating_qc"], "model": service.segmenter().version if service.segmenter() else None}


@router.get("/api/corrosion/inspections")
def inspections(s: Session = Depends(get_session), _: User = Depends(current_user)) -> list[dict]:
    fields = ("id", "unit", "zone", "taken", "suggested", "score", "verified_by", "area_pct", "model_version")
    rows = sorted(service.latest(s).values(), key=lambda r: (r.unit, r.zone))
    return [row_dict(r, *fields) | {"has_map": bool(r.overlay)} for r in rows]


@router.get("/api/corrosion/history/{unit}")
def history(unit: str, s: Session = Depends(get_session), _: User = Depends(current_user)) -> list[dict]:
    """Semua foto satu unit, terbaru lebih dulu."""
    q = select(CorrosionInspection).where(CorrosionInspection.unit == unit_code(s, unit))
    q = q.order_by(CorrosionInspection.taken.desc(), CorrosionInspection.id.desc()).limit(200)
    fields = ("id", "zone", "taken", "suggested", "score", "verified_by", "note")
    return [row_dict(r, *fields) | {"has_map": bool(r.overlay)} for r in s.scalars(q)]


@router.post("/api/corrosion/inspections")
def add_inspection(
    unit: str = Form(), zone: int = Form(), taken: date = Form(), hm: float | None = Form(None, ge=0, allow_inf_nan=False), photo: UploadFile = File(),
    s: Session = Depends(get_session), _: User = Depends(need("mekanik", "foreman")),
) -> dict:
    data = photo.file.read(MAX_PHOTO + 1)
    if len(data) > MAX_PHOTO:
        raise HTTPException(413, "Foto lebih dari 25 MB")
    try:
        row = service.save_photo(s, unit_code(s, unit), zone, taken, hm, data)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    return {"id": row.id, "suggested": row.suggested, "area_pct": row.area_pct, "qc": row.qc}


class ScoreIn(BaseModel):
    score: int = Field(ge=0, le=4)
    note: str = Field(default="", max_length=500)


@router.post("/api/corrosion/inspections/{row_id}/verify")
def verify(row_id: int, body: ScoreIn, s: Session = Depends(get_session), user: User = Depends(need("foreman"))) -> dict:
    row = s.get(CorrosionInspection, row_id)
    if row is None:
        raise HTTPException(404, "Foto tidak ada")
    service.verify(row, body.score, user.name, body.note.strip() or None)
    return {"action": score.action(body.score)}


class CoatingIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    unit: str
    zone: int = Field(ge=1, le=6)
    mo_no: str = Field(min_length=1, max_length=32)
    done: date
    plate_temp_c: float | None = None
    salt_mg_m2: float | None = Field(default=None, ge=0)
    rh_pct: float | None = Field(default=None, ge=0, le=100)
    primer_dry_hours: float | None = Field(default=None, ge=0)
    bubbles: bool | None = None
    dft_um: list[Annotated[float, Field(ge=0)]] = Field(default=[], max_length=200)
    after_photo: str | None = None


@router.post("/api/corrosion/coatings")
def add_coating(body: CoatingIn, s: Session = Depends(get_session), _: User = Depends(need("foreman", "planner"))) -> dict:
    if body.done > date.today():
        raise HTTPException(422, "Tanggal di masa depan")
    data = body.model_dump(exclude={"unit", "zone", "mo_no", "done"})
    job = service.save_coating(s, unit_code(s, body.unit), body.zone, body.mo_no, body.done, data)
    return {"id": job.id, "passed": job.passed, "findings": job.findings}


@router.get("/api/corrosion/coatings")
def coatings(s: Session = Depends(get_session), _: User = Depends(current_user)) -> list[dict]:
    q = select(CoatingJob).order_by(CoatingJob.done.desc()).limit(200)
    return [row_dict(j, "id", "unit", "zone", "mo_no", "done", "passed", "findings", "data") for j in s.scalars(q)]


class ThicknessIn(BaseModel):
    unit: str
    zone: int
    point: str = Field(min_length=1, max_length=32)
    day: date
    mm: float = Field(gt=0, le=200)


@router.post("/api/corrosion/thickness")
def add_thickness(body: ThicknessIn, s: Session = Depends(get_session), user: User = Depends(need("mekanik", "foreman"))) -> dict:
    unit, point = unit_code(s, body.unit), " ".join(body.point.split()).upper()
    if body.zone not in config.load("corrosion")["thickness"]["zones"]:
        raise HTTPException(422, "Tebal plat tidak diukur di zona ini")
    if body.day > date.today():
        raise HTTPException(422, "Tanggal di masa depan")
    if not point:
        raise HTTPException(422, "Nama titik kosong")
    same = (ThicknessReading.unit == unit, ThicknessReading.zone == body.zone, ThicknessReading.point == point, ThicknessReading.day == body.day)
    row = s.scalars(select(ThicknessReading).where(*same)).first() or ThicknessReading(unit=unit, zone=body.zone, point=point, day=body.day)
    row.mm, row.by = body.mm, user.name
    s.add(row)
    s.flush()
    return {"id": row.id}


@router.get("/api/corrosion/thickness/{unit}")
def get_thickness(unit: str, s: Session = Depends(get_session), _: User = Depends(current_user)) -> dict:
    return rate_model.forecast(s, unit_code(s, unit), date.today())


@router.get("/api/images/photo/{row_id}")
def photo_image(row_id: int, s: Session = Depends(get_session), _: User = Depends(current_user)) -> FileResponse:
    row = s.get(CorrosionInspection, row_id)
    return image_file(row and row.photo)


@router.get("/api/images/map/{row_id}")
def map_image(row_id: int, s: Session = Depends(get_session), _: User = Depends(current_user)) -> FileResponse:
    row = s.get(CorrosionInspection, row_id)
    return image_file(row and row.overlay)
