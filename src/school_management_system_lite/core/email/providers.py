from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import aiosmtplib
import structlog

from school_management_system_lite.core.config import get_settings

logger = structlog.get_logger(__name__)


async def send_via_mailtrap(
    subject: str,
    to_email: str,
    html_body: str,
) -> None:
    settings = get_settings()

    message = MIMEMultipart("alternative")

    message["Subject"] = subject
    message["From"] = f"{settings.MAIL_FROM_NAME} <{settings.MAIL_FROM}>"
    message["To"] = to_email

    message.attach(MIMEText(html_body, "html"))

    await aiosmtplib.send(
        message,
        hostname=settings.MAILTRAP_HOST,
        port=settings.MAILTRAP_PORT,
        username=settings.MAILTRAP_USERNAME.get_secret_value(),
        password=settings.MAILTRAP_PASSWORD.get_secret_value(),
        start_tls=True,
    )

    logger.info(
        "email_dispatched_mailtrap",
        to_email=to_email,
        subject=subject,
    )
