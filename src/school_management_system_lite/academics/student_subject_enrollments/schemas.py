from datetime import datetime

from pydantic import BaseModel


class CreateSubjectEnrollmentAdmin(BaseModel):
    subject_id: int


class SubjectEnrollmentResponseAdminDetailed(BaseModel):
    id: int
    student_id: int
    subject_id: int
    group_id: int
    is_active: bool
    enrolled_at: datetime
    withdrawn_at: datetime | None
    created_at: datetime
