from typing import Annotated

from fastapi import APIRouter, Path, Request, Response, status

from school_management_system_lite.academics.student_lifecycle import services
from school_management_system_lite.core.dependencies.auth import require_system_admin
from school_management_system_lite.core.dependencies.database import db_session_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter

router = APIRouter(tags=["Academics Module | Student Lifecycle - System Admin"])


@router.patch(
    "/admin/users/students/{user_id}/graduate",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def graduate_student(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    await services.graduate_student(
        db_session,
        actor_id=authenticated_user.user_id,
        user_id=user_id,
    )


@router.patch(
    "/admin/users/students/{user_id}/withdraw",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def withdraw_student(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    await services.withdraw_student(
        db_session,
        actor_id=authenticated_user.user_id,
        user_id=user_id,
    )


@router.patch(
    "/admin/users/students/{user_id}/expel",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def expel_student(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    await services.expel(
        db_session,
        actor_id=authenticated_user.user_id,
        user_id=user_id,
    )
