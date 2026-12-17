"""Envío de mails.

1. Resend por HTTPS (recomendado; Render gratis bloquea los puertos SMTP): RESEND_API_KEY y MAIL_FROM.
2. SMTP (Gmail con clave de aplicación u otro): SMTP_HOST, SMTP_PORT (587), SMTP_USER, SMTP_PASSWORD, MAIL_FROM.
Sin ninguno no se manda nada: el mail se escribe en el log (útil en desarrollo).
"""
import json
import logging
import os
import smtplib
import urllib.error
import urllib.request
from email.message import EmailMessage

logger = logging.getLogger("gymapi.mail")

RESEND_URL = "https://api.resend.com/emails"


def mail_configured() -> bool:
    return bool(os.getenv("RESEND_API_KEY") or os.getenv("SMTP_HOST"))


def _sender() -> str:
    return os.getenv("MAIL_FROM") or os.getenv("SMTP_USER", "")


def _send_resend(to: str, subject: str, text: str, html: str | None) -> None:
    payload = {"from": _sender(), "to": [to], "subject": subject, "text": text}
    if html:
        payload["html"] = html
    request = urllib.request.Request(
        RESEND_URL, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Authorization": f"Bearer {os.environ['RESEND_API_KEY']}", "Content-Type": "application/json",
                 "User-Agent": "gymsystem-api"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            logger.info("Mail a %s enviado por Resend (%s)", to, response.status)
    except urllib.error.HTTPError as err:
        # 403 típico: el dominio de MAIL_FROM no está verificado en Resend
        logger.error("Resend rechazó el mail a %s: %s %s", to, err.code, err.read().decode("utf-8", "replace")[:300])


def _send_smtp(to: str, subject: str, text: str, html: str | None) -> None:
    msg = EmailMessage()
    msg["From"] = _sender()
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=20) as smtp:
        smtp.starttls()
        user, password = os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD")
        if user and password:
            smtp.login(user, password)
        smtp.send_message(msg)


def send_mail(to: str, subject: str, text: str, html: str | None = None) -> None:
    if not mail_configured():
        logger.warning("Mail sin configurar; mail a %s no enviado.\nAsunto: %s\n%s", to, subject, text)
        return
    try:
        if os.getenv("RESEND_API_KEY"):
            _send_resend(to, subject, text, html)
        else:
            _send_smtp(to, subject, text, html)
    except Exception:  # un mail que falla no debe romper el request (corre en segundo plano)
        logger.exception("No se pudo enviar el mail a %s", to)
