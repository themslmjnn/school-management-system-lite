from datetime import UTC, datetime

import structlog
from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.pagination.utils import calculate_has_more
from school_management_system_lite.core.redis.cache_keys import SubjectCacheKeys
from school_management_system_lite.core.redis.wrappers import get_cache, set_cache
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.core.utils.helpers import (
    get_integrity_error_constraint_name,
)
from school_management_system_lite.subjects import repository as subject_repository
from school_management_system_lite.subjects import schemas as subject_schemas
from school_management_system_lite.subjects.models import Subject
from school_management_system_lite.subjects.utils import (
    exceptions as subject_exceptions,
)
from school_management_system_lite.subjects.utils.enums import SubjectSortField

logger = structlog.get_logger(__name__)


async def create_subject(
    db_session: AsyncSession,
    *,
    actor_id: int,
    payload: subject_schemas.CreateSubjectAdmin,
) -> Subject:
    try:
        new_subject = Subject(
            name=payload.name,
            code=payload.code,
            description=payload.description,
            created_by=actor_id,
        )

        db_session.add(new_subject)
        await db_session.commit()
        await db_session.refresh(new_subject)

    except IntegrityError as exc:
        await db_session.rollback()

        constaint_name = get_integrity_error_constraint_name(exc)

        logger.warning(
            "subject_creation_failed",
            actor_id=actor_id,
            failure_reason="integrity_error",
            constaint_name=constaint_name,
        )

        subject_exceptions.handle_subject_code_integrity_error(constaint_name)

        raise

    logger.info(
        "subject_created",
        actor_id=actor_id,
        new_subject_id=new_subject.id,
    )

    return new_subject


async def list_subjects(
    db_session: AsyncSession,
    *,
    skip: int,
    limit: int,
    filters: subject_schemas.SubjectFilters,
    sort_by: SubjectSortField,
    order: OrderBy,
) -> PaginatedResponse[Subject]:
    subjects, total = await subject_repository.list_subjects(
        db_session,
        skip=skip,
        limit=limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )

    return PaginatedResponse(
        items=subjects,
        total=total,
        skip=skip,
        limit=limit,
        has_more=calculate_has_more(skip, limit, total),
    )


async def get_subject(
    db_session: AsyncSession,
    redis_client: Redis | None,
    subject_id: int,
) -> subject_schemas.SubjectResponseAdminDetailed:
    cache_key = SubjectCacheKeys.detailed_response_key_admin(subject_id)

    cached_value = await get_cache(redis_client, cache_key)
    if cached_value is not None:
        return subject_schemas.SubjectResponseAdminDetailed.model_validate(cached_value)

    subject = await subject_repository.get_by_id(db_session, subject_id)
    if subject is None:
        raise subject_exceptions.SubjectNotFoundError()

    response = subject_schemas.SubjectResponseAdminDetailed.model_validate(subject)

    await set_cache(
        redis_client,
        key=cache_key,
        value=response.model_dump(mode="json"),
        ttl=900,
    )

    return response


async def update_subject(
    db_session: AsyncSession,
    *,
    actor_id: int,
    subject_id: int,
    payload: subject_schemas.UpdateSubjectAdmin,
) -> None:
    subject = await subject_repository.get_by_id(db_session, subject_id)
    if subject is None:
        raise subject_exceptions.SubjectNotFoundError()

    if not payload.model_dump(exclude_unset=True):
        return

    try:
        is_new_value = False

        for field, value in payload.model_dump(exclude_unset=True).items():
            if getattr(subject, field) != value:
                setattr(subject, field, value)

                is_new_value = True

        if not is_new_value:
            return

        await db_session.commit()

    except IntegrityError as exc:
        await db_session.rollback()

        constraint_name = get_integrity_error_constraint_name(exc)

        logger.warning(
            "updating_subject_failed",
            actor_id=actor_id,
            subject_id=subject_id,
            failure_reason="integrity_error",
            constraint_name=constraint_name,
        )

        subject_exceptions.handle_subject_code_integrity_error(constraint_name)

        raise

    logger.info(
        "subject_updated",
        actor_id=actor_id,
        subject_id=subject_id,
    )


async def archive_subject(
    db_session: AsyncSession,
    *,
    actor_id: int,
    subject_id: int,
) -> None:
    subject = await subject_repository.get_by_id(db_session, subject_id)
    if subject is None:
        raise subject_exceptions.SubjectNotFoundError()

    if subject.is_archived:
        raise subject_exceptions.SubjectAlreadyArchivedError()

    subject.is_archived = True
    subject.archived_at = datetime.now(UTC)

    await db_session.commit()

    logger.info(
        "subject_archived",
        actor_id=actor_id,
        subject_id=subject_id,
    )


async def restore_subject(
    db_session: AsyncSession,
    *,
    actor_id: int,
    subject_id: int,
) -> None:
    subject = await subject_repository.get_by_id(db_session, subject_id)
    if subject is None:
        raise subject_exceptions.SubjectNotFoundError()

    if not subject.is_archived:
        raise subject_exceptions.SubjectNotArchivedError()

    subject.is_archived = False
    subject.archived_at = None

    await db_session.commit()

    logger.info(
        "subject_restored",
        actor_id=actor_id,
        subject_id=subject_id,
    )
