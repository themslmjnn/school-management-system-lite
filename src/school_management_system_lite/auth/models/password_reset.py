from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from school_management_system_lite.core.database.base import Base

if TYPE_CHECKING:
    from school_management_system_lite.users.models.user import User


class UserPasswordReset(Base):
    __tablename__ = "user_password_resets"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), unique=True, nullable=False
    )

    password_reset_token_hash: Mapped[str] = mapped_column(unique=True, nullable=False)
    password_reset_token_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="password_reset")  # noqa: UP037
