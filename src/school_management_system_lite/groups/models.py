from datetime import datetime

import sqlalchemy
from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from school_management_system_lite.core.database.base import Base


class Group(Base):
    __tablename__ = "groups"

    name: Mapped[str] = mapped_column(String(10), index=True, nullable=False)
    academic_year: Mapped[str] = mapped_column(String(10), nullable=False)
    grade_level: Mapped[int] = mapped_column(nullable=False)

    max_capacity: Mapped[int] = mapped_column(nullable=False, server_default="25")

    is_archived: Mapped[bool] = mapped_column(
        nullable=False, server_default=sqlalchemy.false()
    )
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    __table_args__ = (
        UniqueConstraint("name", "academic_year", name="uq_groups_name_academic_year"),
    )
