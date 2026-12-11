from uuid import UUID

from sqlalchemy import Enum, ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from .base import BaseModel

USER_ROLES = ("administrator", "healthcare_worker", "viewer")


class User(BaseModel):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint(
            "care_home_id",
            "id",
            name="uq_users_care_home_id",
        ),
    )

    care_home_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("care_homes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(db.String(120), nullable=False)
    email: Mapped[str] = mapped_column(
        db.String(255),
        nullable=False,
        unique=True,
    )
    _password_hash: Mapped[str] = mapped_column(
        "password_hash",
        db.String(255),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(
        Enum(
            *USER_ROLES,
            name="user_role",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    care_home = relationship("CareHome", back_populates="users")
    confirmed_medication_events = relationship(
        "MedicationEvent",
        back_populates="confirmed_by_user",
        foreign_keys="MedicationEvent.confirmed_by_user_id",
        passive_deletes=True,
    )
    confirmed_deliveries = relationship(
        "Delivery",
        back_populates="confirmed_by_user",
        foreign_keys="Delivery.confirmed_by_user_id",
        passive_deletes=True,
    )
    activity_logs = relationship(
        "ActivityLog",
        back_populates="user",
        foreign_keys="ActivityLog.user_id",
        passive_deletes=True,
    )

    @validates("name")
    def normalize_name(self, key, value):
        normalized = value.strip() if isinstance(value, str) else ""
        if not normalized:
            raise ValueError("User name is required.")
        return normalized

    @validates("email")
    def normalize_email(self, key, value):
        normalized = value.strip().casefold() if isinstance(value, str) else ""
        if not normalized:
            raise ValueError("User email is required.")
        return normalized

    @validates("role")
    def validate_role(self, key, value):
        if value not in USER_ROLES:
            raise ValueError(f"Role must be one of: {', '.join(USER_ROLES)}.")
        return value

    @property
    def password_hash(self):
        return self._password_hash

    def set_password(self, password):
        if not isinstance(password, str) or not password:
            raise ValueError("Password must be a non-empty string.")
        self._password_hash = generate_password_hash(password)

    def check_password(self, password):
        stored_hash = getattr(self, "_password_hash", None)
        return bool(
            stored_hash
            and isinstance(password, str)
            and check_password_hash(stored_hash, password)
        )

    def __repr__(self):
        return f"<User {self.email!r}>"
