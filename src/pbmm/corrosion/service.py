"""Simpan foto inspeksi, usulkan score, dan susun alert repainting."""

import hashlib
import os
from datetime import date
from functools import lru_cache
from pathlib import Path

import cv2
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import config, db
from ..core.alerts import Finding
from ..core.db import Unit, now
from . import photo_qc, score
from .segment import Segmenter
from .tables import CoatingJob, CorrosionInspection


@lru_cache
def _segmenter(path: str, mtime: float) -> Segmenter:
    return Segmenter(Path(path))


def segmenter() -> Segmenter | None:
    path = Path(os.getenv("PBMM_CORROSION_MODEL", "models/corrosion.onnx"))
    if not path.exists():
        return None
    model = _segmenter(str(path), path.stat().st_mtime)
    # Model dari gambar buatan hanya bukti bahwa alur latihan jalan. Unit nyata tidak boleh dinilai dengannya.
    if model.meta["data_source"] == "sintetis" and os.getenv("PBMM_DEV") != "1":
        return None
    return model


def save_photo(s: Session, unit: str, zone: int, taken: date, hm: float | None, data: bytes) -> CorrosionInspection:
    """Foto yang tidak lolos quality check tidak disimpan, supaya langsung diulang."""
    zone_name = score.zone_name(zone)
    if s.get(Unit, unit) is None:
        raise ValueError(f"Unit {unit} tidak ada di daftar unit")
    if taken > db.today():
        raise ValueError("Tanggal foto di masa depan")
    digest = hashlib.sha256(data).hexdigest()
    old = s.scalars(select(CorrosionInspection).where(CorrosionInspection.sha256 == digest)).first()
    if old:
        raise ValueError(f"Foto ini sudah dipakai untuk {old.unit} zona {old.zone} tanggal {old.taken}")
    img = photo_qc.decode(data)
    qc = photo_qc.check(img)
    if not qc["ok"]:
        raise ValueError(f"Ulangi foto {zone_name}: {'; '.join(qc['problems'])}")
    folder = Path("corrosion") / unit / taken.isoformat()
    (config.storage_dir() / folder).mkdir(parents=True, exist_ok=True)
    ext = "png" if data[:4] == b"\x89PNG" else "jpg"
    photo = folder / f"zona{zone}_{digest[:12]}.{ext}"
    (config.storage_dir() / photo).write_bytes(data)
    row = CorrosionInspection(unit=unit, zone=zone, taken=taken, hm=hm, photo=str(photo), sha256=digest, qc=qc)
    if model := segmenter():
        mask = model.mask(img)
        row.area_pct = model.area_pct(mask)
        row.suggested = score.suggest(row.area_pct)
        row.model_version = model.version
        overlay = folder / f"zona{zone}_{digest[:12]}_map.jpg"
        cv2.imwrite(str(config.storage_dir() / overlay), model.overlay(img, mask))
        row.overlay = str(overlay)
    s.add(row)
    s.flush()
    return row


def verify(row: CorrosionInspection, value: int, by: str, note: str | None) -> None:
    if value not in range(5):
        raise ValueError("Score harus 0 sampai 4")
    row.score, row.verified_by, row.verified_at, row.note = value, by, now(), note


def save_coating(s: Session, unit: str, zone: int, mo_no: str, done: date, data: dict) -> CoatingJob:
    score.zone_name(zone)
    if s.get(Unit, unit) is None:
        raise ValueError(f"Unit {unit} tidak ada di daftar unit")
    findings = score.coating_qc(data)
    job = CoatingJob(unit=unit, zone=zone, mo_no=mo_no, done=done, data=data, passed=not findings, findings=findings)
    s.add(job)
    s.flush()
    return job


def latest(s: Session) -> dict[tuple[str, int], CorrosionInspection]:
    q = select(CorrosionInspection).order_by(CorrosionInspection.taken, CorrosionInspection.id)
    return {(r.unit, r.zone): r for r in s.scalars(q)}


def findings(s: Session, today: date) -> list[Finding]:
    """Hanya score yang sudah diverifikasi Foreman yang menjadi usulan MO."""
    out = []
    coated: dict[tuple[str, int], CoatingJob] = {}
    for j in s.scalars(select(CoatingJob).order_by(CoatingJob.done, CoatingJob.id)):
        coated[(j.unit, j.zone)] = j
    for (unit, zone), r in latest(s).items():
        name = score.zone_name(zone)
        job = coated.get((unit, zone))
        if r.score is None:
            out.append(Finding("corrosion", "verify", unit, f"Zona {name}: foto menunggu verifikasi score.", "Foreman", f"Foto {r.taken}", str(r.id)))
        elif r.score >= 2 and not (job and job.passed and job.done >= r.taken):
            act = score.action(r.score)
            out.append(Finding("corrosion", f"score_{r.score}", unit, f"Zona {name} score {r.score}. {act['action']}.", act["pic"], f"Foto {r.taken}", str(r.id)))
    for (unit, zone), job in coated.items():
        if not job.passed:
            msg = f"Zona {score.zone_name(zone)}: coating belum lolos. {'; '.join(job.findings)}."
            out.append(Finding("corrosion", "coating_qc", unit, msg, "Foreman", f"MO {job.mo_no}", str(job.id)))
    return out
