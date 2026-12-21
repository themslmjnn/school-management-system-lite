from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Path, Request, Response, status

from school_management_system_lite.core.dependencies.auth import require_system_admin
from school_management_system_lite.core.dependencies.database import db_session_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.subjects import schemas, services

router = APIRouter(tags=["Subjects Module - System Admin & Director"])


@router.post(
    "/groups",
    response_model=schemas.SubjectResponseAdminDetailed,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def create_subject(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    payload: schemas.CreateSubjectAdmin,
):
    return await services.create_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        payload=payload,
    )


@router.patch(
    "/{subject_id}",
    response_model=SubjectResponseDetailed,
    status_code=status.HTTP_200_OK,
)
async def update_subject(
    db_session: db_session_dep,
    subject_id: Annotated[int, Path(ge=1)],
    payload: UpdateSubject,
):
    return await SubjectService.update_subject(db_session, subject_id, payload)


@router.patch("/{subject_id}/archive", status_code=status.HTTP_204_NO_CONTENT)
async def archive_subject(
    db_session: db_session_dep,
    subject_id: Annotated[int, Path(ge=1)],
):
    await SubjectService.archive_subject(db_session, subject_id)


@router.patch("/{subject_id}/restore", status_code=status.HTTP_204_NO_CONTENT)
async def restore_subject(
    db_session: db_session_dep,
    subject_id: Annotated[int, Path(ge=1)],
):
    await SubjectService.restore_subject(db_session, subject_id)


@router.get(
    "", response_model=Sequence[SubjectResponseBase], status_code=status.HTTP_200_OK
)
async def get_subjects(db_session: db_session_dep):
    return await SubjectService.get_subjects(db_session)


@router.get(
    "/{subject_id}",
    response_model=SubjectResponseDetailed,
    status_code=status.HTTP_200_OK,
)
async def get_subject(
    db_session: db_session_dep, subject_id: Annotated[int, Path(ge=1)]
):
    return await SubjectService.get_subject(db_session, subject_id)
