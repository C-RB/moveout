from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    jwt_secret: str
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_ttl_seconds: int = Field(default=900, ge=1, le=900)
    refresh_token_ttl_days: int = Field(default=30, ge=1, le=30)
    password_reset_token_ttl_minutes: int = Field(default=15, ge=1, le=15)
    default_time_zone: str = "America/Santiago"
    argon2_memory_cost_kib: int = Field(default=19_456, ge=19_456, le=262_144)
    argon2_time_cost: int = Field(default=2, ge=2, le=6)
    argon2_parallelism: int = Field(default=1, ge=1, le=4)

    @field_validator("jwt_secret")
    @classmethod
    def jwt_secret_has_sufficient_entropy(cls, value: str) -> str:
        if len(value.encode("utf-8")) < 32:
            raise ValueError("JWT_SECRET debe contener al menos 32 bytes")
        return value

    @field_validator("default_time_zone")
    @classmethod
    def default_time_zone_is_iana(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as error:
            raise ValueError("DEFAULT_TIME_ZONE debe ser una zona IANA válida") from error
        return value


settings = Settings()  # type: ignore[call-arg]
