from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy import Select, String, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.enums import OrderBy
from school_management_system_lite.emails.models import Email
from school_management_system_lite.emails.schemas import EmailFiltersAdmin
from school_management_system_lite.emails.utils.enums import (
    EmailSortField,
    EmailStatus,
    EmailType,
)

RETRY_DELAY = timedelta(minutes=2)


async def get_by_id(db_session: AsyncSession, email_id: int) -> Email | None:
    stmt = select(Email).where(Email.id == email_id)

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def get_by_recipient_email(
    db_session: AsyncSession,
    recipient_email: str,
    email_type: frozenset[EmailType] | None = None,
    status: EmailStatus | None = None,
    order_by: OrderBy = OrderBy.ASC,
) -> Sequence[Email]:
    stmt = select(Email).where(Email.recipient_email == recipient_email)

    if email_type:
        stmt = stmt.where(Email.email_type.in_(email_type))

    if status:
        stmt = stmt.where(Email.status == status)

    if order_by == OrderBy.DESC:
        stmt = stmt.order_by(Email.created_at.desc())

    result = await db_session.execute(stmt)

    return result.scalars().all()


async def get_pending_batch(
    db_session: AsyncSession, *, limit: int = 10
) -> Sequence[Email]:
    query = (
        select(Email)
        .where(
            Email.status == EmailStatus.PENDING,
            Email.scheduled_for <= func.now(),
        )
        .order_by(Email.id.asc())
        .limit(limit)
    )

    result = await db_session.execute(query)

    return result.scalars().all()


def mark_failed_attempt(record: Email, error: str) -> None:
    record.retry_count += 1
    record.last_error = error[:500]

    if record.retry_count >= record.max_retries:
        record.status = EmailStatus.FAILED
    else:
        record.scheduled_for = datetime.now(UTC) + RETRY_DELAY * record.retry_count


def mark_sent(record: Email) -> None:
    record.status = EmailStatus.SENT
    record.sent_at = datetime.now(UTC)


def reset_for_retry(record: Email) -> None:
    record.status = EmailStatus.PENDING
    record.retry_count = 0
    record.last_error = None


def apply_filters(base_query: Select, filters: EmailFiltersAdmin) -> Select:
    if filters.recipient_email:
        base_query = base_query.where(
            Email.recipient_email.icontains(filters.recipient_email, autoescape=True)
        )
    if filters.subject:
        base_query = base_query.where(
            Email.subject.icontains(filters.subject, autoescape=True)
        )

    return base_query


def apply_sorting(
    base_query: Select, sort_by: EmailSortField, order: OrderBy
) -> Select:
    if sort_by not in EmailSortField:
        sort_by = EmailSortField.CREATED_AT

    sort_column = getattr(Email, sort_by)

    if sort_by == EmailSortField.STATUS:
        sort_column = cast(sort_column, String)

    if order == OrderBy.DESC:
        return base_query.order_by(sort_column.desc(), Email.id.desc())

    return base_query.order_by(sort_column.asc(), Email.id.asc())


async def paginate(
    db_session: AsyncSession,
    stmt: Select,
    skip: int,
    limit: int,
) -> tuple[Sequence[Email], int]:

    count_result = await db_session.execute(
        select(func.count()).select_from(stmt.subquery())
    )

    total = count_result.scalar_one()

    result = await db_session.execute(stmt.offset(skip).limit(limit))

    return result.scalars().all(), total


async def list_emails(
    db_session: AsyncSession,
    *,
    skip: int = 0,
    limit: int = 10,
    filters: EmailFiltersAdmin,
    sort_by: EmailSortField = EmailSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
) -> tuple[Sequence[Email], int]:
    stmt = select(Email)

    stmt = apply_filters(stmt, filters)
    stmt = apply_sorting(stmt, sort_by, order)

    return await paginate(db_session, stmt, skip, limit)
