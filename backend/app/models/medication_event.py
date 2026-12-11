from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from ..extensions import db
from .base import BaseModel, UTCDateTime

MEDICATION_EVENT_STATUSES = ("Scheduled", "Pending", "Delivered", "Missed")
CONFIRMATION_METHODS = ("manual", "robot")


class MedicationEvent(BaseModel):
    __tablename__ = "medication_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["care_home_id", "patient_id"],
            ["patients.care_home_id", "patients.id"],
            name="fk_medication_events_patient_home",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["care_home_id", "medicine_id"],
            ["medicines.care_home_id", "medicines.id"],
            name="fk_medication_events_medicine_home",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["care_home_id", "medication_plan_id", "patient_id", "medicine_id"],
            [
                "medication_plans.care_home_id",
                "medication_plans.id",
                "medication_plans.patient_id",
                "medication_plans.medicine_id",
            ],
            name="fk_medication_events_plan_patient_medicine",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["medication_plan_id", "dose_schedule_id"],
            ["dose_schedules.plan_id", "dose_schedules.id"],
            name="fk_medication_events_dose_plan",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["care_home_id", "confirmed_by_user_id"],
            ["users.care_home_id", "users.id"],
            name="fk_medication_events_confirmer_home",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "dose_schedule_id IS NULL OR medication_plan_id IS NOT NULL",
            name="ck_medication_events_dose_requires_plan",
        ),
        UniqueConstraint(
            "care_home_id",
            "id",
            name="uq_medication_events_care_home_id",
        ),
        UniqueConstraint(
            "care_home_id",
            "id",
            "patient_id",
            name="uq_medication_events_home_id_patient",
        ),
        Index(
            "ix_medication_events_home_scheduled",
            "care_home_id",
            "scheduled_at",
        ),
    )

    care_home_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("care_homes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    medication_plan_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    dose_schedule_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    patient_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    medicine_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    patient_name: Mapped[str] = mapped_column(db.String(120), nullable=False)
    medicine_name: Mapped[str] = mapped_column(db.String(120), nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    period: Mapped[str | None] = mapped_column(db.String(20), nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(
            *MEDICATION_EVENT_STATUSES,
            name="medication_event_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
        default="Scheduled",
    )
    source: Mapped[str | None] = mapped_column(db.String(40), nullable=True)
    status_updated_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),
        nullable=True,
    )
    confirmation_method: Mapped[str | None] = mapped_column(
        Enum(
            *CONFIRMATION_METHODS,
            name="medication_event_confirmation_method",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=True,
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),
        nullable=True,
    )
    confirmed_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )

    care_home = relationship(
        "CareHome",
        back_populates="medication_events",
        foreign_keys=[care_home_id],
    )
    medication_plan = relationship(
        "MedicationPlan",
        back_populates="medication_events",
        foreign_keys=[medication_plan_id],
    )
    dose_schedule = relationship(
        "DoseSchedule",
        back_populates="medication_events",
        foreign_keys=[dose_schedule_id],
    )
    patient = relationship(
        "Patient",
        back_populates="medication_events",
        foreign_keys=[patient_id],
    )
    medicine = relationship(
        "Medicine",
        back_populates="medication_events",
        foreign_keys=[medicine_id],
    )
    confirmed_by_user = relationship(
        "User",
        back_populates="confirmed_medication_events",
        foreign_keys=[confirmed_by_user_id],
    )
    deliveries = relationship(
        "Delivery",
        back_populates="medication_event",
        foreign_keys="Delivery.medication_event_id",
        primaryjoin="MedicationEvent.id == foreign(Delivery.medication_event_id)",
        passive_deletes=True,
    )

    @validates("status")
    def validate_status(self, key, value):
        if value not in MEDICATION_EVENT_STATUSES:
            raise ValueError(
                f"Medication event status must be one of: "
                f"{', '.join(MEDICATION_EVENT_STATUSES)}."
            )
        return value

    @validates("confirmation_method")
    def validate_confirmation_method(self, key, value):
        if value is not None and value not in CONFIRMATION_METHODS:
            raise ValueError(
                f"Confirmation method must be one of: "
                f"{', '.join(CONFIRMATION_METHODS)}."
            )
        return value

    def __repr__(self):
        return f"<MedicationEvent {self.id} {self.status}>"
