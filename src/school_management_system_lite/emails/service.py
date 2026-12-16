from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.enums import OrderBy
from school_management_system_lite.core.pagination import PaginatedResponse
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.enums import EmailSortField
from school_management_system_lite.emails.schemas import EmailFiltersAdmin


async def list_emails(
    db_session: AsyncSession,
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
        has_more=skip + limit < total,
    )
