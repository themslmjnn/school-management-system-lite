from typing import Annotated

from fastapi import APIRouter, Path, Request, Response, status

from school_management_system_lite.academics.student_group_assignments import services
from school_management_system_lite.core.dependencies.auth import require_system_admin
from school_management_system_lite.core.dependencies.database import db_session_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter

router = APIRouter(
    tags=["Academics Module | Student Group Assignments - System Admin & Director"]
)


@router.post(
    "/admin/groups/{group_id}/students/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def assign_student_to_group(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    group_id: Annotated[int, Path(ge=1, le=2147483647)],
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    await services.assign_student_to_group(
        db_session,
        actor_id=authenticated_user.user_id,
        group_id=group_id,
        user_id=user_id,
    )


@router.patch(
    "/admin/groups/{group_id}/students/{student_id}/unassign",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def unassign_student_from_group(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    group_id: Annotated[int, Path(ge=1, le=2147483647)],
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    await services.unassign_student_from_group(
        db_session,
        actor_id=authenticated_user.user_id,
        group_id=group_id,
        user_id=user_id,
    )
