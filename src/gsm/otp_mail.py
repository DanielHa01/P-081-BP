"""SMTP submission without exposing provider exception contents."""

import smtplib
import ssl
from contextlib import contextmanager
from email.headerregistry import Address
from email.message import EmailMessage
from html import escape
from pathlib import Path
from string import Template

LOGIN_EMAIL = Template((Path(__file__).parent / "templates" / "login_otp.html").read_text(encoding="utf-8"))


class DeliveryError(Exception):
    def __init__(self, ambiguous=False):
        self.ambiguous = ambiguous


@contextmanager
def verified_transport(config):
    """Open a certificate-verified SMTP transport without submitting a message."""
    context = ssl.create_default_context()
    connection = None
    try:
        if config.smtp_port == 465:
            connection = smtplib.SMTP_SSL(config.smtp_host, config.smtp_port, timeout=5, context=context)
        else:
            connection = smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=5)
            connection.starttls(context=context)
        yield connection
    finally:
        if connection is not None:
            try:
                connection.close()
            except OSError:
                pass


def send_code(config, recipient, code):
    message = EmailMessage()
    message["From"] = Address(display_name=config.smtp_from_name, addr_spec=config.smtp_user)
    message["To"] = Address(addr_spec=recipient)
    message["Subject"] = "Mã đăng nhập GSM-08"
    message.set_content(f"Mã đăng nhập GSM-08 của bạn là {code}. Mã có hiệu lực trong 3 phút.\n")
    message.add_alternative(LOGIN_EMAIL.substitute(code=escape(code)), subtype="html")
    submitting = False
    try:
        with verified_transport(config) as connection:
            connection.login(config.smtp_user, config.smtp_app_password.get_secret_value())
            submitting = True
            connection.send_message(message)
    except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused, smtplib.SMTPDataError):
        raise DeliveryError() from None
    except (OSError, smtplib.SMTPException):
        raise DeliveryError(ambiguous=submitting) from None
