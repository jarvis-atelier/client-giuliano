from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin
from app.models.enums import Combustible, Transmision


class Vehicle(db.Model, TimestampMixin):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )

    marca: Mapped[str] = mapped_column(String(80), nullable=False)
    modelo: Mapped[str] = mapped_column(String(80), nullable=False)
    anio: Mapped[int] = mapped_column(Integer, nullable=False)

    kilometraje: Mapped[Optional[int]] = mapped_column(Integer)
    patente: Mapped[Optional[str]] = mapped_column(String(16))
    vin: Mapped[Optional[str]] = mapped_column(String(32))
    color: Mapped[Optional[str]] = mapped_column(String(40))
    combustible: Mapped[Optional[Combustible]] = mapped_column(
        Enum(Combustible, native_enum=False, length=20)
    )
    transmision: Mapped[Optional[Transmision]] = mapped_column(
        Enum(Transmision, native_enum=False, length=20)
    )
    foto_path: Mapped[Optional[str]] = mapped_column(String(255))

    proxima_revision: Mapped[Optional[date]] = mapped_column(Date)
    ultimo_aceite_km: Mapped[Optional[int]] = mapped_column(Integer)
    presion_psi: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2))
    notas: Mapped[Optional[str]] = mapped_column(Text)

    deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    owner = relationship("User", back_populates="vehicles")

    __table_args__ = (
        CheckConstraint("anio >= 1950 AND anio <= 2100", name="ck_vehicle_anio"),
        CheckConstraint(
            "kilometraje IS NULL OR (kilometraje >= 0 AND kilometraje <= 2000000)",
            name="ck_vehicle_km",
        ),
        CheckConstraint(
            "presion_psi IS NULL OR (presion_psi >= 10 AND presion_psi <= 100)",
            name="ck_vehicle_presion",
        ),
        Index("ix_vehicles_owner", "owner_id"),
    )
