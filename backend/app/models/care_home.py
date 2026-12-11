from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from ..extensions import db
from .base import BaseModel


class CareHome(BaseModel):
    __tablename__ = "care_homes"

    name: Mapped[str] = mapped_column(db.String(120), nullable=False)
    slug: Mapped[str] = mapped_column(
        db.String(80),
        nullable=False,
        unique=True,
        index=True,
    )
    timezone: Mapped[str] = mapped_column(
        db.String(64),
        nullable=False,
        default="UTC",
    )
    is_active: Mapped[bool] = mapped_column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    users = relationship(
        "User",
        back_populates="care_home",
        passive_deletes=True,
    )
    patients = relationship(
        "Patient",
        back_populates="care_home",
        passive_deletes=True,
    )
    medicines = relationship(
        "Medicine",
        back_populates="care_home",
        passive_deletes=True,
    )
    medication_plans = relationship(
        "MedicationPlan",
        back_populates="care_home",
        foreign_keys="MedicationPlan.care_home_id",
        passive_deletes=True,
    )
    medication_events = relationship(
        "MedicationEvent",
        back_populates="care_home",
        foreign_keys="MedicationEvent.care_home_id",
        passive_deletes=True,
    )
    deliveries = relationship(
        "Delivery",
        back_populates="care_home",
        foreign_keys="Delivery.care_home_id",
        passive_deletes=True,
    )
    activity_logs = relationship(
        "ActivityLog",
        back_populates="care_home",
        foreign_keys="ActivityLog.care_home_id",
        passive_deletes=True,
    )

    @validates("name")
    def normalize_name(self, key, value):
        normalized = value.strip() if isinstance(value, str) else ""
        if not normalized:
            raise ValueError("Care home name is required.")
        return normalized

    @validates("slug")
    def normalize_slug(self, key, value):
        normalized = value.strip().lower() if isinstance(value, str) else ""
        if not normalized:
            raise ValueError("Care home slug is required.")
        return normalized

    def __repr__(self):
        return f"<CareHome {self.slug!r}>"
