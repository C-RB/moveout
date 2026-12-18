import uuid
from datetime import date, datetime, time, timedelta, timezone

from fastapi.testclient import TestClient

from conftest import app, create_intervention, create_rule, create_user, run
from app.modules.daily_limit.domain.balance import calculate_balance
from app.modules.daily_limit.domain.rules import DEFAULT_VALUES
from app.shared.logical_day import calcular_dia_logico

URL = "/api/v1/me/rules-state"
APP = "com.app.ejemplo"


def utc_text(instant: datetime) -> str:
    return instant.isoformat().replace("+00:00", "Z")


def today(zone: str = "UTC", reset_time: time = time(0, 0)):
    return calcular_dia_logico(datetime.now(timezone.utc), zone, reset_time)


def set_time_zone(user_id: uuid.UUID, zone: str = "UTC") -> None:
    run("INSERT INTO configuracion (usuario_id, zona_horaria) VALUES (:user, :zone)", user=user_id, zone=zone)


def create_limit(user_id: uuid.UUID, base_minutes: int = 60, apps: tuple[str, ...] = (APP,)) -> None:
    run(
        """INSERT INTO limite_diario (usuario_id, minutos_base, max_extensiones_diarias)
           VALUES (:user, :minutes, 2)""",
        user=user_id,
        minutes=base_minutes,
    )
    for package in apps:
        run("INSERT INTO limite_diario_app (usuario_id, paquete_app) VALUES (:user, :app)", user=user_id, app=package)


def add_usage(user_id: uuid.UUID, seconds: int, *, days_ago: int = 0, app_package: str = APP) -> None:
    # Termina un minuto después del inicio del día, para no caer en el futuro.
    occurred_at = today().starts_at - timedelta(days=days_ago) + timedelta(minutes=1)
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion, fin_sesion,
               fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (:id, :user, :app, :start, :at, :at, :seconds, 1, 1)""",
        id=uuid.uuid4(), user=user_id, app=app_package, start=occurred_at - timedelta(seconds=max(seconds, 1)),
        at=occurred_at, seconds=seconds,
    )


def add_reward(user_id: uuid.UUID, minutes: int = 5, logical_day: date | None = None) -> None:
    """Un premio de ruleta confirmado: +5 en el primer giro, +10 en el tercero (x2)."""
    spin_id = uuid.uuid4()
    spin_number, multiplier = (1, 1) if minutes == 5 else (3, 2)
    run(
        """INSERT INTO giro_ruleta (giro_ruleta_id, intervencion_id, numero_giro, multiplicador,
               tipo_resultado, minutos_premio, fecha_ocurrencia, fecha_validacion, aceptado)
           VALUES (:id, :intervention, :number, :multiplier, 'TIME_PRIZE', :minutes, now(), now(), true)""",
        id=spin_id, intervention=create_intervention(user_id), number=spin_number,
        multiplier=multiplier, minutes=minutes,
    )
    run(
        """INSERT INTO recompensa (recompensa_id, usuario_id, operacion_id, giro_ruleta_id, dia_logico, minutos)
           VALUES (:id, :user, :operation, :spin, :day, :minutes)""",
        id=uuid.uuid4(), user=user_id, operation=uuid.uuid4(), spin=spin_id,
        day=logical_day or today().logical_day, minutes=minutes,
    )


def set_streak(user_id: uuid.UUID, days: int) -> None:
    run(
        "INSERT INTO racha_usuario (usuario_id, racha_actual, mejor_racha) VALUES (:user, :days, :days)",
        user=user_id, days=days,
    )


def test_calcula_el_saldo_del_dia_como_en_el_contrato(client, user_id):
    set_time_zone(user_id)
    create_limit(user_id)
    add_usage(user_id, 2400)
    add_reward(user_id, 5)
    set_streak(user_id, 7)
    rule_id = create_rule(user_id)

    response = client.get(URL)

    assert response.status_code == 200
    day = today()
    data = response.json()["data"]
    assert data["day"] == {
        "logical_day": day.logical_day.isoformat(),
        "starts_at": utc_text(day.starts_at),
        "ends_at": utc_text(day.ends_at),
        "time_zone": "UTC",
        "reset_time": "00:00",
    }
    assert {key: value for key, value in data.items() if key not in ("day", "rules")} == {
        "base_minutes": 60,
        "extra_minutes": 5,
        "effective_minutes": 65,
        "used_seconds": 2400,
        "remaining_seconds": 1500,
        "extension_count": 1,
        "max_daily_extensions": 2,
        "compliant_days": 7,
    }
    assert [rule["id"] for rule in data["rules"]] == [str(rule_id)]
    assert "window_minutes" not in data["rules"][0]


def test_un_premio_de_10_cuenta_como_una_sola_concesion(client, user_id):
    set_time_zone(user_id)
    create_limit(user_id)
    add_reward(user_id, 5)
    add_reward(user_id, 10)

    data = client.get(URL).json()["data"]

    assert (data["extra_minutes"], data["effective_minutes"], data["extension_count"]) == (15, 75, 2)


def test_remaining_seconds_nunca_es_negativo(client, user_id):
    set_time_zone(user_id)
    create_limit(user_id, base_minutes=10)
    add_usage(user_id, 3600)

    data = client.get(URL).json()["data"]

    assert (data["used_seconds"], data["remaining_seconds"]) == (3600, 0)


def test_no_cuenta_recompensas_de_otro_dia_ni_de_otra_persona(client, user_id):
    set_time_zone(user_id)
    create_limit(user_id)
    add_reward(user_id, 5, logical_day=today().logical_day - timedelta(days=1))
    add_reward(create_user(), 10, logical_day=today().logical_day)

    data = client.get(URL).json()["data"]

    assert (data["extra_minutes"], data["extension_count"]) == (0, 0)


def test_solo_cuenta_el_uso_de_hoy_de_las_apps_del_limite(client, user_id):
    set_time_zone(user_id)
    create_limit(user_id, apps=(APP, "com.app.otra"))
    add_usage(user_id, 600)
    add_usage(user_id, 300, app_package="com.app.otra")
    add_usage(user_id, 900, app_package="com.app.libre")
    add_usage(user_id, 1200, days_ago=1)
    add_usage(create_user(), 1500)

    assert client.get(URL).json()["data"]["used_seconds"] == 900


def test_solo_incluye_las_reglas_habilitadas_de_la_persona(client, user_id):
    enabled = create_rule(user_id)
    frequent = create_rule(user_id, "FREQUENT_USE")
    create_rule(user_id, enabled=False)
    create_rule(user_id, deleted=True)
    create_rule(create_user())

    rules = client.get(URL).json()["data"]["rules"]

    assert {rule["id"] for rule in rules} == {str(enabled), str(frequent)}
    assert all(rule["enabled"] for rule in rules)


def test_sin_limite_ni_datos_usa_los_valores_por_defecto(client, user_id):
    data = client.get(URL).json()["data"]

    day = today("America/Santiago")
    assert (data["day"]["time_zone"], data["day"]["starts_at"]) == ("America/Santiago", utc_text(day.starts_at))
    assert (data["base_minutes"], data["effective_minutes"], data["max_daily_extensions"]) == (60, 60, 2)
    assert (data["used_seconds"], data["remaining_seconds"]) == (0, 3600)
    assert (data["compliant_days"], data["rules"]) == (0, [])


def test_aplica_el_limite_pendiente_que_ya_debia_regir(client, user_id):
    set_time_zone(user_id)
    create_limit(user_id)
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:user, 90, '04:00', true, 3, now() - interval '1 minute')""",
        user=user_id,
    )

    data = client.get(URL).json()["data"]

    assert data["day"]["reset_time"] == "04:00"
    assert data["day"]["starts_at"] == utc_text(today(reset_time=time(4, 0)).starts_at)
    assert (data["base_minutes"], data["max_daily_extensions"]) == (90, 3)


def set_pending_time_zone(user_id: uuid.UUID, zone: str, effective_from: str) -> None:
    run(
        f"""INSERT INTO configuracion_pendiente (usuario_id, zona_horaria, vigente_desde)
            VALUES (:user, :zone, now() {effective_from})""",
        user=user_id, zone=zone,
    )


def test_usa_la_zona_pendiente_que_ya_debia_regir_aunque_no_se_haya_aplicado(client, user_id):
    set_time_zone(user_id)
    set_pending_time_zone(user_id, "Asia/Tokyo", "- interval '1 minute'")

    day = client.get(URL).json()["data"]["day"]

    assert (day["time_zone"], day["starts_at"]) == ("Asia/Tokyo", utc_text(today("Asia/Tokyo").starts_at))


def test_ignora_la_zona_pendiente_que_aun_no_rige(client, user_id):
    set_time_zone(user_id)
    set_pending_time_zone(user_id, "Asia/Tokyo", "+ interval '1 hour'")

    assert client.get(URL).json()["data"]["day"]["time_zone"] == "UTC"


def test_sin_token_responde_401():
    response = TestClient(app).get(URL)

    assert response.status_code == 401


def test_las_concesiones_restantes_no_bajan_de_cero():
    balance = calculate_balance(DEFAULT_VALUES, [5, 10, 5], used_seconds=0)

    assert (balance.extension_count, balance.extensions_left) == (3, 0)
    assert calculate_balance(DEFAULT_VALUES, [5], used_seconds=0).extensions_left == 1
