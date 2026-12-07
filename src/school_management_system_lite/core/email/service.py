import asyncio
from collections.abc import Awaitable
from typing import Any

import structlog

from school_management_system_lite.core.email.providers import send_via_mailtrap
from school_management_system_lite.core.exceptions.exceptions import EmailDeliveryError

logger = structlog.get_logger(__name__)


_background_tasks: set[asyncio.Task[None]] = set()


async def send_email(subject: str, to_email: str, html_body: str) -> None:
    """
    Send an email via the configured email provider.

    Raises:
        EmailDeliveryError: If the email provider fails to deliver the email.
    """
    try:
        await send_via_mailtrap(subject, to_email, html_body)

    except Exception as exc:
        raise EmailDeliveryError() from exc


async def send_email_safe(email_operation: Awaitable[Any], **log_context: Any) -> None:
    """
    Execute an email operation without propagating delivery errors.

    Any exception raised by the operation is logged and swallowed. Use this
    for non-critical informational emails where delivery failure does not
    require retry or persistence.

    This must not be used by the email worker, where exceptions must propagate
    so failures can be recorded and retry logic can be applied.
    """

    try:
        await email_operation

    except Exception as exc:
        logger.error(
            "background_email_task_failed",
            error=str(exc),
            error_type=type(exc).__name__,
            **log_context,
        )


def send_email_in_background(
    email_operation: Awaitable[Any], **log_context: Any
) -> None:
    """
    Schedule an email operation as a fire-and-forget background task.

    The task is tracked until completion to prevent premature garbage
    collection. Any delivery failure is logged and does not propagate to the
    caller.
    """

    task = asyncio.create_task(send_email_safe(email_operation, **log_context))

    _background_tasks.add(task)

    task.add_done_callback(_background_tasks.discard)
