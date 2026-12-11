from datetime import time
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .base import BaseModel


class DoseSchedule(BaseModel):
    __tablename__ = "dose_schedules"
    __table_args__ = (
        CheckConstraint(
            "length(trim(period)) > 0",
            name="ck_dose_schedules_period_nonempty",
        ),
        UniqueConstraint(
            "plan_id",
            "period",
            "time",
            name="uq_dose_schedules_plan_period_time",
        ),
        UniqueConstraint(
            "plan_id",
            "id",
            name="uq_dose_schedules_plan_id",
        ),
    )

    plan_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("medication_plans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    period: Mapped[str] = mapped_column(db.String(20), nullable=False)
    time: Mapped[time] = mapped_column(db.Time, nullable=False)

    medication_plan = relationship(
        "MedicationPlan",
        back_populates="dose_schedules",
    )
    medication_events = relationship(
        "MedicationEvent",
        back_populates="dose_schedule",
        foreign_keys="MedicationEvent.dose_schedule_id",
        passive_deletes=True,
    )

    def __repr__(self):
        return f"<DoseSchedule {self.period} {self.time}>"
