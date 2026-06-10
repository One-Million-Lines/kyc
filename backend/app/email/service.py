import logging
import smtplib
from email.mime.text import MIMEText
from ..config import settings

log = logging.getLogger("verifyflow.email")


def send(to: str, subject: str, body: str) -> bool:
    if not settings.SMTP_HOST:
        log.info("[email-dev] to=%s subject=%s\n%s", to, subject, body)
        return True
    try:
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = subject
        msg["From"] = settings.SMTP_FROM
        msg["To"] = to
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
            s.starttls()
            if settings.SMTP_USER:
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            s.sendmail(settings.SMTP_FROM, [to], msg.as_string())
        return True
    except Exception as e:
        log.warning("email send failed: %s", e)
        return False


def verification_link_email(business_name: str, link: str, expires_at: str) -> tuple[str, str]:
    subject = "Please verify your identity"
    body = (
        f"Hi,\n\n{business_name} needs to verify your identity.\n\n"
        f"Please complete the verification using this secure link:\n\n{link}\n\n"
        f"This link expires on {expires_at}.\n\nThank you.\n"
    )
    return subject, body
