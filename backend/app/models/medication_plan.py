from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .base import BaseModel, SoftDeactivationMixin, UTCDateTime


class MedicationPlan(BaseModel, SoftDeactivationMixin):
    __tablename__ = "medication_plans"
    __table_args__ = (
        ForeignKeyConstraint(
            ["care_home_id", "patient_id"],
            ["patients.care_home_id", "patients.id"],
            name="fk_medication_plans_patient_home",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["care_home_id", "medicine_id"],
            ["medicines.care_home_id", "medicines.id"],
            name="fk_medication_plans_medicine_home",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "care_home_id",
            "id",
            name="uq_medication_plans_care_home_id",
        ),
        UniqueConstraint(
            "care_home_id",
            "id",
            "patient_id",
            name="uq_medication_plans_home_id_patient",
        ),
        UniqueConstraint(
            "care_home_id",
            "id",
            "patient_id",
            "medicine_id",
            name="uq_medication_plans_home_id_patient_medicine",
        ),
        CheckConstraint(
            "start_at IS NULL OR end_at IS NULL OR end_at >= start_at",
            name="ck_medication_plans_date_range",
        ),
    )

    care_home_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("care_homes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    medicine_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    legacy_id: Mapped[str | None] = mapped_column(db.String(100), nullable=True)
    quantity: Mapped[str | None] = mapped_column(db.String(80), nullable=True)
    dosage_instructions: Mapped[str | None] = mapped_column(db.Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(db.Text, nullable=True)
    schedule_note: Mapped[str | None] = mapped_column(db.Text, nullable=True)
    start_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    end_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)

    care_home = relationship(
        "CareHome",
        back_populates="medication_plans",
        foreign_keys=[care_home_id],
    )
    patient = relationship(
        "Patient",
        back_populates="medication_plans",
        foreign_keys=[patient_id],
    )
    medicine = relationship(
        "Medicine",
        back_populates="medication_plans",
        foreign_keys=[medicine_id],
    )
    dose_schedules = relationship(
        "DoseSchedule",
        back_populates="medication_plan",
        passive_deletes=True,
        order_by="DoseSchedule.time",
    )
    medication_events = relationship(
        "MedicationEvent",
        back_populates="medication_plan",
        foreign_keys="MedicationEvent.medication_plan_id",
        passive_deletes=True,
    )
    deliveries = relationship(
        "Delivery",
        back_populates="medication_plan",
        foreign_keys="Delivery.medication_plan_id",
        primaryjoin="MedicationPlan.id == foreign(Delivery.medication_plan_id)",
        passive_deletes=True,
    )

    def __repr__(self):
        return f"<MedicationPlan {self.id}>"
