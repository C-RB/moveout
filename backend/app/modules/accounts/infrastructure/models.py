import uuid
from datetime import datetime

from sqlalchemy import DateTime, FetchedValue, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.database import Base


class AccountRow(Base):
    __tablename__ = "usuario"

    user_id: Mapped[uuid.UUID] = mapped_column("usuario_id", primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str | None] = mapped_column("nombre_completo", String(100))
    created_at: Mapped[datetime] = mapped_column(
        "fecha_registro", DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        "fecha_actualizacion",
        DateTime(timezone=True),
        server_default=func.now(),
        server_onupdate=FetchedValue(),
    )
    version: Mapped[int] = mapped_column(
        "version_registro", Integer, server_default=text("1"), server_onupdate=FetchedValue()
    )


class SessionRow(Base):
    __tablename__ = "sesion"

    session_id: Mapped[uuid.UUID] = mapped_column("sesion_id", primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        "usuario_id", ForeignKey("usuario.usuario_id", ondelete="CASCADE"), index=True
    )
    family_id: Mapped[uuid.UUID] = mapped_column("familia_sesion_id", index=True)
    refresh_token_hash: Mapped[str] = mapped_column("token_renovacion_hash", String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        "fecha_creacion", DateTime(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column("fecha_expiracion", DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column("fecha_revocacion", DateTime(timezone=True))


class PasswordResetTokenRow(Base):
    __tablename__ = "token_restablecimiento_password"

    token_id: Mapped[uuid.UUID] = mapped_column(
        "token_restablecimiento_id", primary_key=True, server_default=func.gen_random_uuid()
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        "usuario_id", ForeignKey("usuario.usuario_id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column("token_hash", String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        "fecha_creacion", DateTime(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column("fecha_expiracion", DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column("fecha_uso", DateTime(timezone=True))


class TermsVersionRow(Base):
    __tablename__ = "version_terminos"

    version: Mapped[str] = mapped_column("version_terminos", String(20), primary_key=True)
    text: Mapped[str] = mapped_column("texto", Text)
    published_at: Mapped[datetime] = mapped_column(
        "fecha_publicacion", DateTime(timezone=True), server_default=func.now()
    )


class TermsAcceptanceRow(Base):
    __tablename__ = "aceptacion_terminos"

    user_id: Mapped[uuid.UUID] = mapped_column(
        "usuario_id", ForeignKey("usuario.usuario_id", ondelete="CASCADE"), primary_key=True
    )
    version: Mapped[str] = mapped_column(
        "version_terminos", ForeignKey("version_terminos.version_terminos"), primary_key=True
    )
    accepted_at: Mapped[datetime] = mapped_column(
        "fecha_aceptacion", DateTime(timezone=True), server_default=func.now()
    )


class ConfigurationRow(Base):
    __tablename__ = "configuracion"

    user_id: Mapped[uuid.UUID] = mapped_column(
        "usuario_id", ForeignKey("usuario.usuario_id", ondelete="CASCADE"), primary_key=True
    )
    intervention_level: Mapped[str] = mapped_column(
        "nivel_intervencion", String(20), server_default=text("'SUAVE'")
    )
    time_zone: Mapped[str] = mapped_column("zona_horaria", String(64))
    zone_effective_from: Mapped[datetime | None] = mapped_column("zona_vigente_desde", DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        "fecha_actualizacion",
        DateTime(timezone=True),
        server_default=func.now(),
        server_onupdate=FetchedValue(),
    )
    version: Mapped[int] = mapped_column(
        "version_registro", Integer, server_default=text("1"), server_onupdate=FetchedValue()
    )


class PendingConfigurationRow(Base):
    __tablename__ = "configuracion_pendiente"

    user_id: Mapped[uuid.UUID] = mapped_column(
        "usuario_id",
        ForeignKey("configuracion.usuario_id", ondelete="CASCADE"),
        primary_key=True,
    )
    time_zone: Mapped[str] = mapped_column("zona_horaria", String(64))
    effective_from: Mapped[datetime] = mapped_column("vigente_desde", DateTime(timezone=True))


class UserConfigurationVersionRow(Base):
    __tablename__ = "version_configuracion_usuario"

    user_id: Mapped[uuid.UUID] = mapped_column(
        "usuario_id", ForeignKey("usuario.usuario_id", ondelete="CASCADE"), primary_key=True
    )
    version: Mapped[int] = mapped_column(
        "version_configuracion", Integer, server_default=text("1")
    )
