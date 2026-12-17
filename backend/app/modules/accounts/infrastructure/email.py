import smtplib
import ssl
from email.message import EmailMessage

from app.shared.config import Settings, settings


class SmtpPasswordResetEmailSender:
    def __init__(self, config: Settings = settings):
        self._config = config

    @property
    def disponible(self) -> bool:
        return bool(self._config.smtp_host.strip() and self._config.smtp_from_email.strip())

    def enviar_restablecimiento(self, correo: str, token: str) -> None:
        if not self.disponible:
            raise RuntimeError("El envío de correo no está configurado")

        mensaje = EmailMessage()
        mensaje["Subject"] = "Restablecimiento de contraseña de MoveOut"
        mensaje["From"] = self._config.smtp_from_email
        mensaje["To"] = correo
        mensaje.set_content(
            "Recibimos una solicitud para restablecer tu contraseña de MoveOut.\n\n"
            f"Usa este token dentro de los próximos {self._config.password_reset_token_ttl_minutes} minutos:\n"
            f"{token}\n\n"
            "Si no solicitaste este cambio, puedes ignorar este correo."
        )

        contexto_tls = ssl.create_default_context()
        if self._config.smtp_use_ssl:
            with smtplib.SMTP_SSL(
                self._config.smtp_host,
                self._config.smtp_port,
                timeout=self._config.smtp_timeout_seconds,
                context=contexto_tls,
            ) as servidor:
                self._autenticar_y_enviar(servidor, mensaje)
            return

        with smtplib.SMTP(
            self._config.smtp_host,
            self._config.smtp_port,
            timeout=self._config.smtp_timeout_seconds,
        ) as servidor:
            if self._config.smtp_starttls:
                servidor.ehlo()
                servidor.starttls(context=contexto_tls)
                servidor.ehlo()
            self._autenticar_y_enviar(servidor, mensaje)

    def _autenticar_y_enviar(self, servidor: smtplib.SMTP, mensaje: EmailMessage) -> None:
        if self._config.smtp_username:
            servidor.login(self._config.smtp_username, self._config.smtp_password)
        servidor.send_message(mensaje)
