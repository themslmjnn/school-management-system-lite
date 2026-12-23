from fastapi import APIRouter, Request, Response, status

from school_management_system_lite.academics.student_subject_enrollments import (
    schemas as academics_schemas,
)
from school_management_system_lite.academics.student_subject_enrollments import (
    services as academics_service,
)
from school_management_system_lite.core.auth.authorization import SystemAdminDep
from school_management_system_lite.core.dependencies import DBSessionDep, IntIdPathDep
from school_management_system_lite.core.limiter import get_user_identifier, limiter

router = APIRouter(tags=["Academics Module | Student subject enrollments"])


@router.post(
    "/admin/groups/{group_id}/students/{user_id}/subject-enrollments",
    response_model=academics_schemas.SubjectEnrollmentResponseAdminDetailed,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def enroll_student_in_subject(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
    group_id: IntIdPathDep,
    payload: academics_schemas.CreateSubjectEnrollmentAdmin,
):
    return await academics_service.enroll_student_in_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
        group_id=group_id,
        payload=payload,
    )


@router.patch(
    "/admin/groups/{group_id}/students/{user_id}/subject-enrollments/{enrollment_id}/unenroll",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def unenroll_student_from_subject(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
    group_id: IntIdPathDep,
    enrollment_id: IntIdPathDep,
):
    return await academics_service.unenroll_student_in_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
        group_id=group_id,
        enrollment_id=enrollment_id,
    )
