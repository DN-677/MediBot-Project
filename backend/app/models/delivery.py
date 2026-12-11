from datetime import datetime
from uuid import UUID

from sqlalchemy import (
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
from .medication_event import CONFIRMATION_METHODS

DELIVERY_STATUSES = ("Scheduled", "In progress", "Completed")


class Delivery(BaseModel):
    __tablename__ = "deliveries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["care_home_id", "medication_event_id"],
            ["medication_events.care_home_id", "medication_events.id"],
            name="fk_deliveries_event_home",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["care_home_id", "medication_event_id", "patient_id"],
            [
                "medication_events.care_home_id",
                "medication_events.id",
                "medication_events.patient_id",
            ],
            name="fk_deliveries_event_patient",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["care_home_id", "medication_plan_id"],
            ["medication_plans.care_home_id", "medication_plans.id"],
            name="fk_deliveries_plan_home",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["care_home_id", "medication_plan_id", "patient_id"],
            [
                "medication_plans.care_home_id",
                "medication_plans.id",
                "medication_plans.patient_id",
            ],
            name="fk_deliveries_plan_patient",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["care_home_id", "patient_id"],
            ["patients.care_home_id", "patients.id"],
            name="fk_deliveries_patient_home",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["care_home_id", "confirmed_by_user_id"],
            ["users.care_home_id", "users.id"],
            name="fk_deliveries_confirmer_home",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "care_home_id",
            "id",
            name="uq_deliveries_care_home_id",
        ),
        Index(
            "ix_deliveries_home_scheduled",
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
    medication_event_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    medication_plan_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    patient_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    patient_name: Mapped[str | None] = mapped_column(db.String(120), nullable=True)
    medicine_name: Mapped[str | None] = mapped_column(db.String(120), nullable=True)
    station: Mapped[str | None] = mapped_column(db.String(80), nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(
            *DELIVERY_STATUSES,
            name="delivery_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
        default="Scheduled",
    )
    scheduled_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),
        nullable=True,
    )
    confirmation_method: Mapped[str | None] = mapped_column(
        Enum(
            *CONFIRMATION_METHODS,
            name="delivery_confirmation_method",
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
        back_populates="deliveries",
        foreign_keys=[care_home_id],
    )
    medication_event = relationship(
        "MedicationEvent",
        back_populates="deliveries",
        foreign_keys=[medication_event_id],
        primaryjoin="MedicationEvent.id == foreign(Delivery.medication_event_id)",
    )
    medication_plan = relationship(
        "MedicationPlan",
        back_populates="deliveries",
        foreign_keys=[medication_plan_id],
        primaryjoin="MedicationPlan.id == foreign(Delivery.medication_plan_id)",
    )
    patient = relationship(
        "Patient",
        back_populates="deliveries",
        foreign_keys=[patient_id],
    )
    confirmed_by_user = relationship(
        "User",
        back_populates="confirmed_deliveries",
        foreign_keys=[confirmed_by_user_id],
    )

    @validates("status")
    def validate_status(self, key, value):
        if value not in DELIVERY_STATUSES:
            raise ValueError(
                f"Delivery status must be one of: {', '.join(DELIVERY_STATUSES)}."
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
        return f"<Delivery {self.id} {self.status}>"
