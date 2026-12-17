"""Envío de mails por SMTP (Resend, Gmail con clave de aplicación o cualquier otro proveedor).

Variables de entorno: SMTP_HOST, SMTP_PORT (587), SMTP_USER, SMTP_PASSWORD, MAIL_FROM.
Sin SMTP_HOST no se manda nada: el mail se escribe en el log (útil en desarrollo).
"""
import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger("gymapi.mail")


def mail_configured() -> bool:
    return bool(os.getenv("SMTP_HOST"))


def send_mail(to: str, subject: str, text: str, html: str | None = None) -> None:
    if not mail_configured():
        logger.warning("SMTP sin configurar; mail a %s no enviado.\nAsunto: %s\n%s", to, subject, text)
        return
    msg = EmailMessage()
    msg["From"] = os.getenv("MAIL_FROM", os.getenv("SMTP_USER", ""))
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    try:
        with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=20) as smtp:
            smtp.starttls()
            user, password = os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD")
            if user and password:
                smtp.login(user, password)
            smtp.send_message(msg)
    except Exception:  # un mail que falla no debe romper el request (corre en segundo plano)
        logger.exception("No se pudo enviar el mail a %s", to)
