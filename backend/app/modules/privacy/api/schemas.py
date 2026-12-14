import uuid
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictStr,
    field_validator,
    model_validator,
)

from app.modules.privacy.domain.entities import PrivacyRequest, PrivacyRequestValues

PrivacyRequestType = Literal["ACCESS", "RECTIFICATION", "ERASURE", "OBJECTION", "PORTABILITY"]


class RequestChangesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: StrictStr | None = Field(default=None, max_length=254)
    name: StrictStr | None = Field(default=None, max_length=100)

    @field_validator("email", "name")
    @classmethod
    def not_blank(cls, value):
        if value is not None and not value.strip():
            raise ValueError("must not be blank")
        return value

    @model_validator(mode="after")
    def require_email_or_name(self) -> "RequestChangesIn":
        if self.email is None and self.name is None:
            raise ValueError("send email or name")
        return self


class PrivacyRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: uuid.UUID
    type: PrivacyRequestType
    details: StrictStr | None = None
    changes: RequestChangesIn | None = None

    @model_validator(mode="after")
    def validate_for_type(self) -> "PrivacyRequestIn":
        if self.type == "RECTIFICATION":
            if self.changes is None:
                raise ValueError("changes required for RECTIFICATION")
        elif self.changes is not None:
            raise ValueError("changes only allowed for RECTIFICATION")
        return self

    def to_values(self) -> PrivacyRequestValues:
        return PrivacyRequestValues(
            type=self.type,
            details=self.details,
            new_email=self.changes.email if self.changes else None,
            new_name=self.changes.name if self.changes else None,
        )


class PrivacyRequestResultOut(BaseModel):
    download_url: str
    expires_at: datetime | None


class PrivacyRequestOut(BaseModel):
    id: uuid.UUID
    type: str
    status: str
    requested_at: datetime
    completed_at: datetime | None
    result: PrivacyRequestResultOut | None

    @classmethod
    def from_request(cls, request: PrivacyRequest) -> "PrivacyRequestOut":
        result = None
        if request.download_url is not None:
            result = PrivacyRequestResultOut(
                download_url=request.download_url,
                expires_at=request.download_expires_at,
            )
        return cls(
            id=request.id,
            type=request.values.type,
            status=request.status,
            requested_at=request.requested_at,
            completed_at=request.completed_at,
            result=result,
        )


class PrivacyRequestResponse(BaseModel):
    data: PrivacyRequestOut
