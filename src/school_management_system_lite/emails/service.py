import structlog
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.pagination.utils import calculate_has_more
from school_management_system_lite.core.redis.cache_keys import EmailsCacheKeys
from school_management_system_lite.core.redis.wrappers import get_cache, set_cache
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.schemas import (
    EmailFiltersAdmin,
    EmailResponseAdminDetailed,
)
from school_management_system_lite.emails.utils.enums import EmailSortField, EmailStatus
from school_management_system_lite.emails.utils.exceptions import EmailNotFoundError

logger = structlog.get_logger(__name__)


async def list_emails(
    db_session: AsyncSession,
    *,
    skip: int,
    limit: int,
    filters: EmailFiltersAdmin,
    sort_by: EmailSortField,
    order: OrderBy,
) -> PaginatedResponse:
    emails, total = await email_repository.list_emails(
        db_session,
        skip=skip,
        limit=limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )

    return PaginatedResponse(
        items=emails,
        total=total,
        skip=skip,
        limit=limit,
        has_more=calculate_has_more(skip, limit, total),
    )


async def get_email(
    db_session: AsyncSession,
    redis_client: Redis | None,
    email_id: int,
) -> EmailResponseAdminDetailed:
    cache_key = EmailsCacheKeys.detailed_response_key_admin(email_id)

    cached_value = await get_cache(redis_client, cache_key)
    if cached_value is not None:
        return EmailResponseAdminDetailed.model_validate(cached_value)

    emails = await email_repository.get_by_id(db_session, email_id)
    if emails is None:
        raise EmailNotFoundError()

    response = EmailResponseAdminDetailed.model_validate(emails)

    await set_cache(redis_client, cache_key, response.model_dump(mode="json"), ttl=900)

    return response


async def retry_failed_email(
    db_session: AsyncSession, *, actor_id: int, email_id: int
) -> None:
    failed_email = await email_repository.get_by_id(db_session, email_id)
    if failed_email is None:
        raise EmailNotFoundError()

    if failed_email.status == EmailStatus.FAILED:
        email_repository.reset_for_retry(failed_email)

    await db_session.commit()

    logger.info(
        "failed_email_scheduled_for_retry",
        email_id=email_id,
        actor_id=actor_id,
    )
