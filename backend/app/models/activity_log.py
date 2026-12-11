from uuid import UUID

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from ..extensions import db
from .base import CreatedAtMixin, UUIDPrimaryKeyMixin


class ActivityLog(db.Model, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "activity_logs"

    care_home_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("care_homes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    action: Mapped[str] = mapped_column(db.String(120), nullable=False)
    entity_type: Mapped[str | None] = mapped_column(db.String(80), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(db.String(100), nullable=True)
    details: Mapped[dict | list | None] = mapped_column(db.JSON, nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(
            ["care_home_id", "user_id"],
            ["users.care_home_id", "users.id"],
            name="fk_activity_logs_user_home",
            ondelete="RESTRICT",
        ),
    )

    care_home = relationship(
        "CareHome",
        back_populates="activity_logs",
        foreign_keys=[care_home_id],
    )
    user = relationship(
        "User",
        back_populates="activity_logs",
        foreign_keys=[user_id],
    )

    @validates("action")
    def validate_action(self, key, value):
        normalized = value.strip() if isinstance(value, str) else ""
        if not normalized:
            raise ValueError("Activity log action is required.")
        return normalized

    def __repr__(self):
        return f"<ActivityLog {self.action!r}>"
