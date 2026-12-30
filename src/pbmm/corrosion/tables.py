"""Tabel korosi."""

from datetime import date, datetime

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..core.db import Base


class CorrosionInspection(Base):
    """Foto inspeksi per zona, usulan model, dan score dari Foreman."""

    __tablename__ = "corrosion_inspections"
    id: Mapped[int] = mapped_column(primary_key=True)
    unit: Mapped[str] = mapped_column(ForeignKey("units.code"), index=True)
    zone: Mapped[int]
    taken: Mapped[date]
    hm: Mapped[float | None]
    photo: Mapped[str]
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    qc: Mapped[dict] = mapped_column(JSON, default=dict)
    model_version: Mapped[str | None] = mapped_column(String(64))
    area_pct: Mapped[dict | None] = mapped_column(JSON)
    overlay: Mapped[str | None]
    suggested: Mapped[int | None]
    score: Mapped[int | None]
    verified_by: Mapped[str | None] = mapped_column(String(64))
    verified_at: Mapped[datetime | None]
    note: Mapped[str | None]


class ThicknessReading(Base):
    """Tebal plat dari ultrasonic thickness gauge. Titik yang sama harus diukur ulang di tempat yang sama."""

    __tablename__ = "thickness_readings"
    __table_args__ = (UniqueConstraint("unit", "zone", "point", "day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    unit: Mapped[str] = mapped_column(ForeignKey("units.code"), index=True)
    zone: Mapped[int]
    point: Mapped[str] = mapped_column(String(32))
    day: Mapped[date]
    mm: Mapped[float]
    by: Mapped[str] = mapped_column(String(64))


class CoatingJob(Base):
    """Hasil quality check setelah repainting."""

    __tablename__ = "coating_jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    unit: Mapped[str] = mapped_column(ForeignKey("units.code"), index=True)
    zone: Mapped[int]
    mo_no: Mapped[str] = mapped_column(String(32))
    done: Mapped[date]
    data: Mapped[dict] = mapped_column(JSON)
    passed: Mapped[bool]
    findings: Mapped[list] = mapped_column(JSON, default=list)
