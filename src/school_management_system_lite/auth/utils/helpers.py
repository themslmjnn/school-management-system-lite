from school_management_system_lite.auth.utils.constants import USER_AGENT_MAX_LENGTH


def normalize_email(email: str) -> str:
    """
    Normalize an email entered at login so it matches the stored form.

    Stored emails are ASCII and lowercase (see validate_email). Surrounding
    whitespace is stripped, and ASCII input is lowercased. Non-ASCII input is
    returned without lowercasing: some characters, such as the Kelvin sign,
    lowercase into ASCII letters and would otherwise match a real account.
    Such input can never match a stored email, so the lookup simply finds
    no user.
    """

    stripped_email = email.strip()

    if not stripped_email.isascii():
        return stripped_email

    return stripped_email.lower()


def normalize_user_agent(user_agent: str | None) -> str | None:
    """
    Make a client-supplied User-Agent safe to store.

    Strips whitespace, truncates to the column length so an oversized header
    cannot fail the insert, and turns an empty value into None.
    """

    if user_agent is None:
        return None

    normalized_user_agent = user_agent.strip()[:USER_AGENT_MAX_LENGTH]

    return normalized_user_agent or None
