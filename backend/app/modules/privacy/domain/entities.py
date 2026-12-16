import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class PrivacyRequestValues:
    type: str
    details: str | None
    new_email: str | None
    new_name: str | None


@dataclass(frozen=True)
class PrivacyRequest:
    id: uuid.UUID
    user_id: uuid.UUID
    values: PrivacyRequestValues
    status: str
    requested_at: datetime
    completed_at: datetime | None
    download_url: str | None
    download_expires_at: datetime | None

    def was_created_by(self, values: PrivacyRequestValues) -> bool:
        return self.values == values


@dataclass(frozen=True)
class ConsentEvent:
    event_id: uuid.UUID
    user_id: uuid.UUID
    purpose_code: str
    text_version: str
    state: str
    occurred_at: datetime


@dataclass(frozen=True)
class Terms:
    version: str
    text: str


@dataclass(frozen=True)
class Purpose:
    code: str
    version: str
    text: str
    optional: bool
    data_types: list[str]
    duration: str
    third_party_disclosure: str | None


@dataclass(frozen=True)
class Notices:
    terms: Terms | None
    purposes: list[Purpose]
