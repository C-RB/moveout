from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.modules.accounts.application.authentication_service import AuthenticatedAccount
from app.modules.accounts.application.session_service import RotatedCredentials
from app.modules.accounts.domain.policies import (
    normalizar_contrasena,
    normalizar_nombre,
)


def _normalizar_texto_de_entrada(valor: object) -> str:
    if not isinstance(valor, str):
        raise ValueError("Debe ser un texto")
    return normalizar_contrasena(valor)


def _normalizar_nombre_de_entrada(valor: object) -> str | None:
    if valor is not None and not isinstance(valor, str):
        raise ValueError("El nombre debe ser un texto")
    return normalizar_nombre(valor)


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=15, max_length=128)
    password_confirmation: str = Field(min_length=15, max_length=128)
    terms_accepted: Literal[True]
    terms_version: str = Field(min_length=1, max_length=20)
    adult_confirmed: Literal[True]
    name: str | None = Field(default=None, max_length=100)

    @field_validator("email")
    @classmethod
    def correo_respeta_limite_de_almacenamiento(cls, correo: EmailStr) -> str:
        normalizado = str(correo).strip()
        if len(normalizado) > 254:
            raise ValueError("El correo no puede superar 254 caracteres")
        return normalizado

    @field_validator("password", "password_confirmation", mode="before")
    @classmethod
    def contrasena_se_normaliza_antes_de_validar_longitud(cls, contrasena: str) -> str:
        return _normalizar_texto_de_entrada(contrasena)

    @field_validator("name", mode="before")
    @classmethod
    def nombre_se_recorta_y_valida(cls, nombre: str | None) -> str | None:
        return _normalizar_nombre_de_entrada(nombre)

    @model_validator(mode="after")
    def confirmacion_de_contrasena_coincide(self):
        if self.password != self.password_confirmation:
            raise ValueError("La confirmación de contraseña no coincide")
        return self


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def correo_respeta_limite_de_almacenamiento(cls, correo: EmailStr) -> str:
        normalizado = str(correo).strip()
        if len(normalizado) > 254:
            raise ValueError("El correo no puede superar 254 caracteres")
        return normalizado

    @field_validator("password", mode="before")
    @classmethod
    def contrasena_se_normaliza(cls, contrasena: str) -> str:
        return _normalizar_texto_de_entrada(contrasena)


class AccountOut(BaseModel):
    id: UUID
    email: EmailStr
    name: str | None
    created_at: datetime


class TokenPairOut(BaseModel):
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int = Field(ge=1, le=900)
    refresh_token: str
    refresh_expires_at: datetime


class AuthDataOut(BaseModel):
    user: AccountOut
    tokens: TokenPairOut


class AuthResponse(BaseModel):
    data: AuthDataOut

    @classmethod
    def desde_cuenta_autenticada(cls, resultado: AuthenticatedAccount) -> "AuthResponse":
        return cls(
            data=AuthDataOut(
                user=AccountOut(
                    id=resultado.account.id,
                    email=resultado.account.email,
                    name=resultado.account.name,
                    created_at=resultado.account.created_at,
                ),
                tokens=TokenPairOut(
                    access_token=resultado.access_token,
                    expires_in=resultado.expires_in,
                    refresh_token=resultado.refresh_token,
                    refresh_expires_at=resultado.refresh_expires_at,
                ),
            )
        )


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: str = Field(min_length=32, max_length=512)


class LogoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: str = Field(min_length=32, max_length=512)


class TokenPairResponse(BaseModel):
    data: TokenPairOut

    @classmethod
    def desde_credenciales(cls, credenciales: RotatedCredentials) -> "TokenPairResponse":
        return cls(
            data=TokenPairOut(
                access_token=credenciales.access_token,
                expires_in=credenciales.expires_in,
                refresh_token=credenciales.refresh_token,
                refresh_expires_at=credenciales.refresh_expires_at,
            )
        )


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def correo_respeta_limite_de_almacenamiento(cls, correo: EmailStr) -> str:
        normalizado = str(correo).strip()
        if len(normalizado) > 254:
            raise ValueError("El correo no puede superar 254 caracteres")
        return normalizado


class ForgotPasswordData(BaseModel):
    status: Literal["REQUEST_ACCEPTED"]


class ForgotPasswordResponse(BaseModel):
    data: ForgotPasswordData


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reset_token: str = Field(min_length=32, max_length=512)
    password: str = Field(min_length=15, max_length=128)
    password_confirmation: str = Field(min_length=15, max_length=128)

    @field_validator("password", "password_confirmation", mode="before")
    @classmethod
    def contrasena_se_normaliza_antes_de_validar_longitud(cls, contrasena: str) -> str:
        return _normalizar_texto_de_entrada(contrasena)

    @model_validator(mode="after")
    def confirmacion_de_contrasena_coincide(self):
        if self.password != self.password_confirmation:
            raise ValueError("La confirmación de contraseña no coincide")
        return self


class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)

    @field_validator("name", mode="before")
    @classmethod
    def nombre_se_recorta_y_valida(cls, nombre: str) -> str:
        return _normalizar_nombre_de_entrada(nombre)  # type: ignore[return-value]


class ProfileOut(BaseModel):
    id: UUID
    email: EmailStr
    name: str | None
    created_at: datetime
    version: int
    updated_at: datetime
    intervention_level: Literal["SUAVE", "INSISTENCIA", "LIMITACION"]
    gamification: "GamificationSummaryOut"


class GamificationSummaryOut(BaseModel):
    streak_days: int = Field(ge=0)
    challenge_completed: bool
    trophies_unlocked: int = Field(ge=0)


class ProfileResponse(BaseModel):
    data: ProfileOut


class ProfileSettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intervention_level: Literal["SUAVE", "INSISTENCIA", "LIMITACION"] | None = None
    time_zone: str | None = Field(default=None, min_length=1, max_length=64)

    @model_validator(mode="after")
    def requiere_un_campo(self):
        if not self.model_fields_set or not any(
            getattr(self, field) is not None for field in self.model_fields_set
        ):
            raise ValueError("Debe indicar al menos un ajuste")
        return self


class PendingTimeZoneOut(BaseModel):
    time_zone: str
    effective_from: datetime


class ProfileSettingsOut(BaseModel):
    intervention_level: Literal["SUAVE", "INSISTENCIA", "LIMITACION"]
    time_zone: str
    version: int
    updated_at: datetime
    pending: PendingTimeZoneOut | None

    @classmethod
    def from_settings(cls, config, pending) -> "ProfileSettingsOut":
        return cls(
            intervention_level=config.intervention_level,
            time_zone=config.time_zone,
            version=config.version,
            updated_at=config.updated_at,
            pending=(PendingTimeZoneOut(time_zone=pending.time_zone, effective_from=pending.effective_from)
                     if pending is not None else None),
        )


class ProfileSettingsResponse(BaseModel):
    data: ProfileSettingsOut
