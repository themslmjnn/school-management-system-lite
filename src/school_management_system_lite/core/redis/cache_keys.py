class UsersCacheKeys:
    @staticmethod
    def detailed_student_response_key_admin(user_id: int) -> str:
        return f"admin:users:students:{user_id}:response:detailed"

    @staticmethod
    def detailed_staff_response_key_admin(user_id: int) -> str:
        return f"admin:users:staff:{user_id}:response:detailed"

    @staticmethod
    def detailed_response_key_staff(user_id: int) -> str:
        return f"staff:users:{user_id}:response:detailed"

    @staticmethod
    def detailed_response_key_self(user_id: int) -> str:
        return f"self:users:{user_id}:response:detailed"
