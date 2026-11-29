from httpx import AsyncClient

from school_management_system_lite.core.email.service import send_email


async def send_email_changed_notification(
    resend_client: AsyncClient | None, old_email: str, new_email: str
) -> None:
    subject = "Your SMS Lite account email was changed"

    html_body = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>

        <body
            style="
                margin: 0;
                padding: 0;
                font-family: Arial, sans-serif;
                background-color: #f5f6f8;
                color: #374151;
            "
        >
            <div style="padding: 40px 20px;">
                <div
                    style="
                        max-width: 560px;
                        margin: 0 auto;
                        background-color: #ffffff;
                        border-radius: 10px;
                        padding: 40px;
                        box-sizing: border-box;
                    "
                >
                    <h1
                        style="
                            margin: 0 0 30px;
                            font-size: 22px;
                            color: #1f2937;
                        "
                    >
                        SMS Lite
                    </h1>

                    <h2
                        style="
                            margin: 0 0 20px;
                            font-size: 20px;
                            color: #1f2937;
                        "
                    >
                        Your email address was changed
                    </h2>

                    <p style="line-height: 1.6; margin: 0 0 16px;">
                        The email address associated with your account was
                        recently changed.
                    </p>

                    <div
                        style="
                            margin: 24px 0;
                            padding: 16px 20px;
                            background-color: #f9fafb;
                            border-radius: 6px;
                        "
                    >
                        <table
                            style="
                                width: 100%;
                                border-collapse: collapse;
                            "
                        >
                            <tr>
                                <td
                                    style="
                                        padding: 10px 0;
                                        color: #6b7280;
                                        font-size: 14px;
                                    "
                                >
                                    Old email
                                </td>
                                <td
                                    style="
                                        padding: 10px 0;
                                        font-weight: bold;
                                        color: #374151;
                                    "
                                >
                                    {old_email}
                                </td>
                            </tr>

                            <tr>
                                <td
                                    style="
                                        padding: 10px 0;
                                        color: #6b7280;
                                        font-size: 14px;
                                    "
                                >
                                    New email
                                </td>
                                <td
                                    style="
                                        padding: 10px 0;
                                        font-weight: bold;
                                        color: #374151;
                                    "
                                >
                                    {new_email}
                                </td>
                            </tr>
                        </table>
                    </div>

                    <p style="line-height: 1.6; margin: 0 0 16px;">
                        If you made this change, no further action is needed.
                    </p>

                    <p
                        style="
                            font-size: 14px;
                            line-height: 1.6;
                            color: #6b7280;
                            margin: 24px 0 0;
                        "
                    >
                        If you did not request this change, please contact your
                        school administrator immediately.
                    </p>
                </div>

                <p
                    style="
                        text-align: center;
                        font-size: 12px;
                        color: #9ca3af;
                        margin-top: 20px;
                    "
                >
                    © SMS Lite
                </p>
            </div>
        </body>
        </html>
    """

    await send_email(
        resend_client,
        subject,
        to_email=old_email,
        html_body=html_body,
    )
