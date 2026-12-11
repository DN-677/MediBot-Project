from uuid import UUID

from sqlalchemy import ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from ..extensions import db
from .base import BaseModel, SoftDeactivationMixin


class Medicine(BaseModel, SoftDeactivationMixin):
    __tablename__ = "medicines"
    __table_args__ = (
        UniqueConstraint(
            "care_home_id",
            "id",
            name="uq_medicines_care_home_id",
        ),
        UniqueConstraint(
            "care_home_id",
            "medicine_code",
            name="uq_medicines_home_code",
        ),
    )

    care_home_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("care_homes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    legacy_id: Mapped[str | None] = mapped_column(db.String(100), nullable=True)
    medicine_code: Mapped[str] = mapped_column(db.String(80), nullable=False)
    name: Mapped[str] = mapped_column(db.String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(db.Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(db.Text, nullable=True)

    care_home = relationship("CareHome", back_populates="medicines")
    medication_plans = relationship(
        "MedicationPlan",
        back_populates="medicine",
        foreign_keys="MedicationPlan.medicine_id",
        passive_deletes=True,
    )
    medication_events = relationship(
        "MedicationEvent",
        back_populates="medicine",
        foreign_keys="MedicationEvent.medicine_id",
        passive_deletes=True,
    )

    @validates("medicine_code")
    def normalize_medicine_code(self, key, value):
        normalized = value.strip().upper() if isinstance(value, str) else ""
        if not normalized:
            raise ValueError("Medicine code is required.")
        return normalized

    @validates("name")
    def normalize_name(self, key, value):
        normalized = value.strip() if isinstance(value, str) else ""
        if not normalized:
            raise ValueError("Medicine name is required.")
        return normalized

    def __repr__(self):
        return f"<Medicine {self.medicine_code!r}>"
