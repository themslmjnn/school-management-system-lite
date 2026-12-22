from typing import Annotated

from fastapi import APIRouter, Path, Request, Response, status

from school_management_system_lite.academics.student_subject_enrollments import (
    schemas,
    services,
)
from school_management_system_lite.core.dependencies.auth import require_system_admin
from school_management_system_lite.core.dependencies.database import db_session_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter

router = APIRouter(tags=["Academics Module | Student subject enrollments"])


@router.post(
    "/admin/groups/{group_id}/students/{student_id}/subject-enrollments",
    response_model=schemas.SubjectEnrollmentResponseAdminDetailed,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def enroll_student_in_subject(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    group_id: Annotated[int, Path(ge=1, le=2147483647)],
    student_id: Annotated[int, Path(ge=1, le=2147483647)],
    payload: schemas.CreateSubjectEnrollmentAdmin,
):
    return await services.enroll_student_in_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        group_id=group_id,
        student_id=student_id,
        payload=payload,
    )


@router.patch(
    "/admin/groups/{group_id}/students/{student_id}/subject-enrollments/{enrollment_id}/unenroll",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def unenroll_student_from_subject(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    group_id: Annotated[int, Path(ge=1, le=2147483647)],
    student_id: Annotated[int, Path(ge=1, le=2147483647)],
    subject_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    return await services.enroll_student_in_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        group_id=group_id,
        student_id=student_id,
        subject_id=subject_id,
    )
