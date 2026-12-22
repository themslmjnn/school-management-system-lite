class UserCacheKeys:
    @staticmethod
    def student_detailed_response_key_admin(user_id: int) -> str:
        return f"admin:users:students:{user_id}:response:detailed"

    @staticmethod
    def staff_detailed_response_key_admin(user_id: int) -> str:
        return f"admin:users:staff:{user_id}:response:detailed"

    @staticmethod
    def detailed_response_key_self(user_id: int) -> str:
        return f"self:users:{user_id}:response:detailed"


class EmailCacheKeys:
    @staticmethod
    def detailed_response_key_admin(email_id: int) -> str:
        return f"admin:emails:{email_id}:response:detailed"


class GroupCacheKeys:
    @staticmethod
    def detailed_response_key_admin(group_id: int) -> str:
        return f"admin:groups:{group_id}:response:detailed"


class SubjectCacheKeys:
    @staticmethod
    def detailed_response_key_admin(subject_id: int) -> str:
        return f"admin:subjects:{subject_id}:response:detailed"
