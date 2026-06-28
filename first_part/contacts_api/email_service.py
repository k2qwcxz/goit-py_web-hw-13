import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig, MessageType
from pydantic import EmailStr

from contacts_api.auth import auth_service

load_dotenv()

conf = ConnectionConfig(
    MAIL_USERNAME=os.getenv("MAIL_USERNAME"),
    MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
    MAIL_FROM=os.getenv("MAIL_FROM"),
    MAIL_PORT=int(os.getenv("MAIL_PORT", 465)),
    MAIL_SERVER=os.getenv("MAIL_SERVER"),
    MAIL_FROM_NAME="Contacts API",
    MAIL_STARTTLS=False,
    MAIL_SSL_TLS=True,
    USE_CREDENTIALS=True,
    VALIDATE_CERTS=True,
    TEMPLATE_FOLDER=Path(__file__).parent / "email_templates",
)

#==============================================================================================#
async def send_verification_email(email: EmailStr, first_name: str, host: str):
    try:
        token_verification = await auth_service.create_email_token({"sub": email})

        message = MessageSchema(
            subject="Підтвердження електронної пошти",
            recipients=[email],
            template_body={
                "host": host,
                "first_name": first_name,
                "token": token_verification,
            },
            subtype=MessageType.html,
        )

        fm = FastMail(conf)
        await fm.send_message(message, template_name="verify_email.html")
    except Exception as e:
        print(f"Email sending error: {e}")

from contacts_api.auth import auth_service

#==============================================================================================#
async def send_reset_password_email(email: EmailStr, first_name: str, host: str):
    try:
        token = await auth_service.create_email_token({"sub": email})

        message = MessageSchema(
            subject="Скидання паролю",
            recipients=[email],
            template_body={
                "host": host,
                "first_name": first_name,
                "token": token,
            },
            subtype=MessageType.html,
        )

        fm = FastMail(conf)
        await fm.send_message(message, template_name="reset_password.html")
    except Exception as e:
        print(f"Email sending error: {e}")