from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from ..extensions import db
from .base import BaseModel, SoftDeactivationMixin


class Patient(BaseModel, SoftDeactivationMixin):
    __tablename__ = "patients"
    __table_args__ = (
        CheckConstraint(
            "age >= 0 AND age <= 120",
            name="ck_patients_age_range",
        ),
        UniqueConstraint(
            "care_home_id",
            "id",
            name="uq_patients_care_home_id",
        ),
    )

    care_home_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("care_homes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    legacy_id: Mapped[str | None] = mapped_column(db.String(100), nullable=True)
    name: Mapped[str] = mapped_column(db.String(120), nullable=False)
    age: Mapped[int] = mapped_column(db.Integer, nullable=False)
    room: Mapped[str | None] = mapped_column(db.String(50), nullable=True)
    bed_number: Mapped[str | None] = mapped_column(db.String(20), nullable=True)
    station: Mapped[str | None] = mapped_column(db.String(80), nullable=True)
    medication_status: Mapped[str | None] = mapped_column(
        db.String(80),
        nullable=True,
    )
    condition: Mapped[str | None] = mapped_column(db.Text, nullable=True)

    care_home = relationship("CareHome", back_populates="patients")
    medication_plans = relationship(
        "MedicationPlan",
        back_populates="patient",
        foreign_keys="MedicationPlan.patient_id",
        passive_deletes=True,
    )
    medication_events = relationship(
        "MedicationEvent",
        back_populates="patient",
        foreign_keys="MedicationEvent.patient_id",
        passive_deletes=True,
    )
    deliveries = relationship(
        "Delivery",
        back_populates="patient",
        foreign_keys="Delivery.patient_id",
        passive_deletes=True,
    )

    @validates("name")
    def normalize_name(self, key, value):
        normalized = value.strip() if isinstance(value, str) else ""
        if not normalized:
            raise ValueError("Patient name is required.")
        return normalized

    @validates("age")
    def validate_age(self, key, value):
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 120:
            raise ValueError("Patient age must be an integer from 0 to 120.")
        return value

    def __repr__(self):
        return f"<Patient {self.name!r}>"
