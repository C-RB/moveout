import uuid
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.modules.accounts.domain.entities import (
    Account,
    PasswordResetToken,
    PendingTimeZone,
    TermsVersion,
    UserConfiguration,
    UserSession,
)
from app.modules.accounts.domain.policies import CorreoYaRegistradoError
from app.modules.accounts.infrastructure.models import (
    AccountRow,
    ConfigurationRow,
    PasswordResetTokenRow,
    SessionRow,
    TermsAcceptanceRow,
    TermsVersionRow,
    UserConfigurationVersionRow,
    PendingConfigurationRow,
)
from app.modules.accounts.domain.timezone_rules import calcular_proximo_reinicio


def _cuenta_to_entity(row: AccountRow) -> Account:
    return Account(
        id=row.user_id,
        email=row.email,
        password_hash=row.password_hash,
        name=row.name,
        created_at=row.created_at,
        updated_at=row.updated_at,
        version=row.version,
    )


def _sesion_to_entity(row: SessionRow) -> UserSession:
    return UserSession(
        id=row.session_id,
        user_id=row.user_id,
        family_id=row.family_id,
        refresh_token_hash=row.refresh_token_hash,
        created_at=row.created_at,
        expires_at=row.expires_at,
        revoked_at=row.revoked_at,
    )


def _token_restablecimiento_to_entity(row: PasswordResetTokenRow) -> PasswordResetToken:
    return PasswordResetToken(
        id=row.token_id,
        user_id=row.user_id,
        token_hash=row.token_hash,
        created_at=row.created_at,
        expires_at=row.expires_at,
        used_at=row.used_at,
    )


class SqlAccountRepository:
    def __init__(self, session: Session):
        self._session = session

    def get(self, user_id: uuid.UUID, *, for_update: bool = False) -> Account | None:
        query = select(AccountRow).where(AccountRow.user_id == user_id)
        if for_update:
            query = query.with_for_update()
        row = self._session.scalars(
            query.execution_options(populate_existing=True)
        ).first()
        return _cuenta_to_entity(row) if row else None

    def get_by_email(
        self, normalized_email: str, *, for_update: bool = False
    ) -> Account | None:
        query = select(AccountRow).where(AccountRow.email == normalized_email)
        if for_update:
            query = query.with_for_update()
        row = self._session.scalars(query.execution_options(populate_existing=True)).first()
        return _cuenta_to_entity(row) if row else None

    def add(self, account: Account) -> Account:
        row = AccountRow(
            user_id=account.id,
            email=account.email,
            password_hash=account.password_hash,
            name=account.name,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as error:
            restriccion = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if restriccion == "usuario_email_key":
                raise CorreoYaRegistradoError from error
            raise
        return _cuenta_to_entity(row)

    def update_password(self, user_id: uuid.UUID, password_hash: str) -> bool:
        result = self._session.execute(
            update(AccountRow)
            .where(AccountRow.user_id == user_id)
            .values(password_hash=password_hash)
        )
        return result.rowcount == 1

    def update_name(self, user_id: uuid.UUID, name: str | None, expected_version: int) -> Account | None:
        result = self._session.execute(
            update(AccountRow)
            .where(AccountRow.user_id == user_id, AccountRow.version == expected_version)
            .values(name=name)
        )
        if result.rowcount != 1:
            return None
        self._session.flush()
        return self.get(user_id)

    def profile_summary(self, user_id: uuid.UUID, time_zone: str, now: datetime) -> dict:
        local_day = now.astimezone(ZoneInfo(time_zone)).date()
        week_start = local_day - timedelta(days=local_day.weekday())
        row = self._session.execute(
            text("""
                SELECT
                  COALESCE((SELECT racha_actual FROM racha_usuario WHERE usuario_id = :user_id), 0) AS streak_days,
                  COALESCE((SELECT completado FROM desafio_semanal
                            WHERE usuario_id = :user_id AND semana_inicio = :week_start), false) AS challenge_completed,
                  (SELECT count(*) FROM trofeo_usuario
                    WHERE usuario_id = :user_id AND fecha_desbloqueo IS NOT NULL) AS trophies_unlocked
            """),
            {"user_id": user_id, "week_start": week_start},
        ).mappings().one()
        return dict(row)


class SqlSessionRepository:
    def __init__(self, session: Session):
        self._session = session

    def get_by_refresh_hash(
        self, token_hash: str, *, for_update: bool = False
    ) -> UserSession | None:
        query = select(SessionRow).where(SessionRow.refresh_token_hash == token_hash)
        if for_update:
            query = query.with_for_update()
        row = self._session.scalars(query).first()
        return _sesion_to_entity(row) if row else None

    def add(self, session: UserSession) -> None:
        self._session.add(
            SessionRow(
                session_id=session.id,
                user_id=session.user_id,
                family_id=session.family_id,
                refresh_token_hash=session.refresh_token_hash,
                created_at=session.created_at,
                expires_at=session.expires_at,
                revoked_at=session.revoked_at,
            )
        )
        self._session.flush()

    def rotate_refresh(
        self,
        session_id: uuid.UUID,
        expected_hash: str,
        replacement: UserSession,
        now: datetime,
    ) -> bool:
        if replacement.id == session_id:
            raise ValueError("La rotación debe crear un identificador de sesión nuevo")
        current = self._session.scalars(
            select(SessionRow)
            .where(SessionRow.session_id == session_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).first()
        if (
            current is None
            or current.refresh_token_hash != expected_hash
            or current.revoked_at is not None
            or current.expires_at <= now
        ):
            return False
        if replacement.user_id != current.user_id or replacement.family_id != current.family_id:
            raise ValueError("La sesión nueva debe conservar usuario y familia")
        current.revoked_at = now
        self._session.flush()
        self.add(replacement)
        return True

    def revoke_session(self, session_id: uuid.UUID, now: datetime) -> bool:
        result = self._session.execute(
            update(SessionRow)
            .where(SessionRow.session_id == session_id, SessionRow.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        return result.rowcount == 1

    def revoke_family(self, family_id: uuid.UUID, now: datetime) -> int:
        result = self._session.execute(
            update(SessionRow)
            .where(SessionRow.family_id == family_id, SessionRow.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        return result.rowcount or 0

    def revoke_user_sessions(self, user_id: uuid.UUID, now: datetime) -> int:
        result = self._session.execute(
            update(SessionRow)
            .where(SessionRow.user_id == user_id, SessionRow.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        return result.rowcount or 0

    def is_active(self, session_id: uuid.UUID, user_id: uuid.UUID, now: datetime) -> bool:
        return self._session.scalar(
            select(SessionRow.session_id).where(
                SessionRow.session_id == session_id,
                SessionRow.user_id == user_id,
                SessionRow.revoked_at.is_(None),
                SessionRow.expires_at > now,
            )
        ) is not None


class SqlPasswordResetRepository:
    def __init__(self, session: Session):
        self._session = session

    def get_by_hash(
        self, token_hash: str, *, for_update: bool = False
    ) -> PasswordResetToken | None:
        query = select(PasswordResetTokenRow).where(PasswordResetTokenRow.token_hash == token_hash)
        if for_update:
            query = query.with_for_update()
        row = self._session.scalars(query.execution_options(populate_existing=True)).first()
        return _token_restablecimiento_to_entity(row) if row else None

    def add(self, token: PasswordResetToken) -> None:
        self._session.add(
            PasswordResetTokenRow(
                token_id=token.id,
                user_id=token.user_id,
                token_hash=token.token_hash,
                created_at=token.created_at,
                expires_at=token.expires_at,
                used_at=token.used_at,
            )
        )
        self._session.flush()

    def mark_used(self, token_id: uuid.UUID, now: datetime) -> bool:
        result = self._session.execute(
            update(PasswordResetTokenRow)
            .where(
                PasswordResetTokenRow.token_id == token_id,
                PasswordResetTokenRow.used_at.is_(None),
                PasswordResetTokenRow.expires_at > now,
            )
            .values(used_at=now)
        )
        return result.rowcount == 1

    def invalidate_for_user(self, user_id: uuid.UUID, now: datetime) -> int:
        result = self._session.execute(
            update(PasswordResetTokenRow)
            .where(
                PasswordResetTokenRow.user_id == user_id,
                PasswordResetTokenRow.used_at.is_(None),
            )
            .values(used_at=now)
        )
        return result.rowcount or 0


class SqlTermsRepository:
    def __init__(self, session: Session):
        self._session = session

    def get_version(self, version: str) -> TermsVersion | None:
        row = self._session.get(TermsVersionRow, version)
        if row is None:
            return None
        return TermsVersion(row.version, row.text, row.published_at)

    def record_acceptance(self, user_id: uuid.UUID, version: str, accepted_at: datetime) -> None:
        self._session.add(
            TermsAcceptanceRow(user_id=user_id, version=version, accepted_at=accepted_at)
        )
        self._session.flush()


class SqlConfigurationRepository:
    def __init__(self, session: Session):
        self._session = session

    def create_initial(self, user_id: uuid.UUID, time_zone: str) -> UserConfiguration:
        row = ConfigurationRow(user_id=user_id, time_zone=time_zone)
        self._session.add_all(
            [row, UserConfigurationVersionRow(user_id=user_id, version=1)]
        )
        self._session.flush()
        return UserConfiguration(
            user_id=row.user_id,
            intervention_level=row.intervention_level,
            time_zone=row.time_zone,
            updated_at=row.updated_at,
            version=row.version,
            zone_effective_from=row.zone_effective_from,
        )

    def get(self, user_id: uuid.UUID) -> UserConfiguration | None:
        row = self._session.get(ConfigurationRow, user_id, populate_existing=True)
        if row is None:
            return None
        return UserConfiguration(
            user_id=row.user_id,
            intervention_level=row.intervention_level,
            time_zone=row.time_zone,
            updated_at=row.updated_at,
            version=row.version,
            zone_effective_from=row.zone_effective_from,
        )

    def get_snapshot(
        self, user_id: uuid.UUID,
    ) -> tuple[UserConfiguration | None, PendingTimeZone | None]:
        config = self.get(user_id)
        pending = self._session.get(PendingConfigurationRow, user_id, populate_existing=True)
        return config, self._pending_to_entity(pending)

    def get_effective(self, user_id: uuid.UUID, now: datetime) -> tuple[UserConfiguration | None, PendingTimeZone | None]:
        row = self._session.scalars(
            select(ConfigurationRow).where(ConfigurationRow.user_id == user_id).with_for_update()
            .execution_options(populate_existing=True)
        ).first()
        if row is None:
            return None, None
        pending = self._session.get(PendingConfigurationRow, user_id, populate_existing=True)
        if pending is not None and pending.effective_from <= now:
            row.time_zone = pending.time_zone
            row.zone_effective_from = pending.effective_from
            self._session.delete(pending)
            self._session.execute(text("SELECT incrementar_configuracion(:usuario)"), {"usuario": user_id})
            self._session.flush()
            pending = None
            row = self._session.scalars(
                select(ConfigurationRow).where(ConfigurationRow.user_id == user_id)
                .execution_options(populate_existing=True)
            ).one()
        config = UserConfiguration(
            row.user_id, row.intervention_level, row.time_zone, row.updated_at, row.version, row.zone_effective_from,
        )
        return config, self._pending_to_entity(pending)

    def update_settings(
        self, user_id: uuid.UUID, *, intervention_level: str | None,
        time_zone: str | None, now: datetime,
    ) -> tuple[UserConfiguration, PendingTimeZone | None]:
        row = self._session.scalars(
            select(ConfigurationRow).where(ConfigurationRow.user_id == user_id).with_for_update()
            .execution_options(populate_existing=True)
        ).one()
        pending = self._session.get(PendingConfigurationRow, user_id, populate_existing=True)
        effective_changed = False
        resource_changed = False
        if intervention_level is not None and intervention_level != row.intervention_level:
            row.intervention_level = intervention_level
            effective_changed = resource_changed = True
        if time_zone is not None:
            if time_zone == row.time_zone:
                if pending is not None:
                    self._session.delete(pending)
                    pending = None
                    resource_changed = True
            else:
                reset_time = self._session.scalar(
                    text("SELECT hora_reinicio FROM limite_diario WHERE usuario_id = :user_id"),
                    {"user_id": user_id},
                ) or time(0, 0)
                effective_from = calcular_proximo_reinicio(now, row.time_zone, reset_time)
                if pending is None:
                    pending = PendingConfigurationRow(
                        user_id=user_id, time_zone=time_zone, effective_from=effective_from
                    )
                    self._session.add(pending)
                    resource_changed = True
                elif pending.time_zone != time_zone or pending.effective_from != effective_from:
                    pending.time_zone = time_zone
                    pending.effective_from = effective_from
                    resource_changed = True
        if effective_changed:
            self._session.execute(text("SELECT incrementar_configuracion(:usuario)"), {"usuario": user_id})
        if resource_changed and row.version == 1 and row.zone_effective_from is None:
            row.zone_effective_from = row.updated_at
        elif resource_changed and not effective_changed:
            # El trigger mantiene el ETag coherente también al cambiar solo el pendiente.
            self._session.execute(
                update(ConfigurationRow).where(ConfigurationRow.user_id == user_id)
                .values(time_zone=ConfigurationRow.time_zone)
            )
        self._session.flush()
        return self.get(user_id), self._pending_to_entity(pending)

    @staticmethod
    def _pending_to_entity(row: PendingConfigurationRow | None) -> PendingTimeZone | None:
        if row is None:
            return None
        return PendingTimeZone(row.user_id, row.time_zone, row.effective_from)
