from httpx import AsyncClient

from school_management_system_lite.core.email.service import send_email


async def send_account_activated_email(
    resend_client: AsyncClient | None, to_email: str
) -> None:
    subject = "Your SMS Lite account has been activated"

    html_body = """
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
        </head>
        <body style="
            margin:0;
            padding:0;
            font-family:Arial,sans-serif;
            background-color:#f5f6f8;
            color:#374151;
        ">
            <div style="padding:40px 20px;">
                <div style="
                    max-width:560px;
                    margin:0 auto;
                    background-color:#ffffff;
                    border-radius:10px;
                    padding:40px;
                    box-sizing:border-box;
                ">
                    <h1 style="
                        margin:0 0 30px;
                        font-size:22px;
                        color:#1f2937;
                    ">
                        SMS Lite
                    </h1>

                    <h2 style="
                        margin:0 0 20px;
                        font-size:20px;
                        color:#1f2937;
                    ">
                        Your account has been activated
                    </h2>

                    <p style="
                        margin:0 0 16px;
                        line-height:1.6;
                    ">
                        Your SMS Lite account has been successfully activated.
                    </p>

                    <div style="
                        margin:24px 0;
                        padding:16px;
                        background-color:#f9fafb;
                        border-radius:6px;
                    ">
                        <p style="
                            margin:0;
                            font-size:14px;
                            line-height:1.6;
                            color:#6b7280;
                        ">
                            You can now sign in and use your SMS Lite account.
                        </p>
                    </div>

                    <p style="
                        margin:0;
                        line-height:1.6;
                    ">
                        No further action is required.
                    </p>
                </div>

                <p style="
                    text-align:center;
                    font-size:12px;
                    color:#9ca3af;
                    margin-top:20px;
                ">
                    © SMS Lite
                </p>
            </div>
        </body>
        </html>
    """

    await send_email(
        resend_client,
        subject,
        to_email,
        html_body,
    )
