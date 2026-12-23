from datetime import UTC, datetime

import structlog
from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.pagination.utils import calculate_has_more
from school_management_system_lite.core.redis.cache_keys import GroupCacheKeys
from school_management_system_lite.core.redis.wrappers import get_cache, set_cache
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.core.utils.helpers import (
    get_integrity_error_constraint_name,
)
from school_management_system_lite.groups import repository as group_repository
from school_management_system_lite.groups import schemas as group_schemas
from school_management_system_lite.groups.models import Group
from school_management_system_lite.groups.utils import exceptions as group_exceptions
from school_management_system_lite.groups.utils.enums import GroupSortField

logger = structlog.get_logger(__name__)


async def create_group(
    db_session: AsyncSession,
    *,
    actor_id: int,
    payload: group_schemas.CreateGroupAdmin,
) -> Group:
    try:
        new_group = Group(
            name=payload.name,
            academic_year=payload.academic_year,
            grade_level=payload.grade_level,
            max_capacity=payload.max_capacity,
            created_by=actor_id,
        )

        db_session.add(new_group)
        await db_session.commit()
        await db_session.refresh(new_group)

    except IntegrityError as exc:
        await db_session.rollback()

        constaint_name = get_integrity_error_constraint_name(exc)

        logger.warning(
            "group_creation_failed",
            actor_id=actor_id,
            failure_reason="integrity_error",
            constaint_name=constaint_name,
        )

        group_exceptions.handle_duplicate_group_integrity_error(exc)

        raise

    logger.info(
        "group_created",
        actor_id=actor_id,
        new_group_id=new_group.id,
    )

    return new_group


async def list_groups(
    db_session: AsyncSession,
    *,
    skip: int,
    limit: int,
    filters: group_schemas.GroupFilters,
    sort_by: GroupSortField,
    order: OrderBy,
) -> PaginatedResponse[Group]:
    groups, total = await group_repository.list_groups(
        db_session,
        skip=skip,
        limit=limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )

    return PaginatedResponse(
        items=groups,
        total=total,
        skip=skip,
        limit=limit,
        has_more=calculate_has_more(skip, limit, total),
    )


async def get_group(
    db_session: AsyncSession,
    redis_client: Redis | None,
    group_id: int,
) -> group_schemas.GroupResponseAdminDetailed:
    cache_key = GroupCacheKeys.detailed_response_key_admin(group_id)

    cached_value = await get_cache(redis_client, cache_key)
    if cached_value is not None:
        return group_schemas.GroupResponseAdminDetailed.model_validate(cached_value)

    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise group_exceptions.GroupNotFoundError()

    response = group_schemas.GroupResponseAdminDetailed.model_validate(group)

    await set_cache(
        redis_client,
        key=cache_key,
        value=response.model_dump(mode="json"),
        ttl=900,
    )

    return response


async def update_group(
    db_session: AsyncSession,
    *,
    actor_id: int,
    group_id: int,
    payload: group_schemas.UpdateGroupAdmin,
) -> None:
    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise group_exceptions.GroupNotFoundError()

    if not payload.model_dump(exclude_unset=True):
        return

    try:
        is_new_value = False

        for field, value in payload.model_dump(exclude_unset=True).items():
            if getattr(group, field) != value:
                setattr(group, field, value)

                is_new_value = True

        if not is_new_value:
            return

        await db_session.commit()

    except IntegrityError as exc:
        await db_session.rollback()

        constraint_name = get_integrity_error_constraint_name(exc)

        logger.warning(
            "updating_group_failed",
            actor_id=actor_id,
            group_id=group_id,
            failure_reason="integrity_error",
            constraint_name=constraint_name,
        )

        group_exceptions.handle_duplicate_group_integrity_error(constraint_name)

        raise

    logger.info(
        "group_updated",
        actor_id=actor_id,
        group_id=group_id,
    )


async def archive_group(
    db_session: AsyncSession,
    *,
    actor_id: int,
    group_id: int,
) -> None:
    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise group_exceptions.GroupNotFoundError()

    if group.is_archived:
        raise group_exceptions.GroupAlreadyArchivedError()

    group.is_archived = True
    group.archived_at = datetime.now(UTC)

    await db_session.commit()

    logger.info(
        "group_archived",
        actor_id=actor_id,
        group_id=group_id,
    )


async def restore_group(
    db_session: AsyncSession,
    *,
    actor_id: int,
    group_id: int,
) -> None:
    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise group_exceptions.GroupNotFoundError()

    if not group.is_archived:
        raise group_exceptions.GroupNotArchivedError()

    group.is_archived = False
    group.archived_at = None

    await db_session.commit()

    logger.info(
        "group_restored",
        actor_id=actor_id,
        group_id=group_id,
    )
