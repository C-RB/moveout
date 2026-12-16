import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from conftest import create_intervention, create_user, run
from app.shared.database import engine

PAUSE_TYPES = {
    "ESTIRAMIENTO_RAPIDO", "RESET_POSTURA", "PAUSA_OCULAR",
    "CAMINAR_UNOS_PASOS", "BAJO_IMPACTO", "EJERCICIOS_CORTOS",
}


def column(statement: str) -> set:
    with engine.connect() as connection:
        return set(connection.scalars(text(statement)))


def test_los_tipos_de_pausa_son_los_del_contrato():
    assert column("SELECT tipo_pausa FROM tipo_pausa") == PAUSE_TYPES


def test_la_pausa_guarda_su_id_local_y_la_version_de_configuracion():
    columns = column("SELECT column_name FROM information_schema.columns WHERE table_name = 'pausa'")

    assert {"pausa_local_id", "version_configuracion"} <= columns


def test_los_estados_de_intervencion_son_los_del_contrato():
    definition = column(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = 'intervencion_estado_valido'"
    ).pop()

    assert "'PAUSE_COMPLETED'" in definition
    assert "'LIMITED'" in definition
    assert "APP_LIMITED" not in definition


def test_un_ejercicio_no_se_publica_sin_dos_revisores():
    with pytest.raises(DBAPIError, match="2 revisores"):
        run(
            """INSERT INTO ejercicio (nombre, categoria, dificultad, series, repeticiones,
                   segundos_por_repeticion, espacio_requerido, referencia_fuente, publicado)
               VALUES ('Sin revisión', 'ESTIRAMIENTO', 1, 1, 5, 4, 'Libre', 'Fuente', true)"""
        )


def insertar_regla(tipo: str, **parametros):
    columnas = ", ".join(["usuario_id", "tipo_regla", *parametros])
    valores = ", ".join([":usuario", ":tipo", *(f":{nombre}" for nombre in parametros)])
    run(
        f"INSERT INTO regla (regla_id, {columnas}) VALUES (gen_random_uuid(), {valores})",
        usuario=create_user(), tipo=tipo, **parametros,
    )


def test_la_regla_guarda_los_parametros_del_contrato():
    columns = column("SELECT column_name FROM information_schema.columns WHERE table_name = 'regla'")

    assert {"minutos_maximos", "minutos_descanso", "minutos_uso_maximo", "minutos_ventana"} <= columns
    assert "ventana_horas" not in columns


@pytest.mark.parametrize("tipo, parametros", [
    ("LONG_SESSION", {"minutos_maximos": 30, "minutos_descanso": 5}),
    ("LONG_SESSION", {"minutos_maximos": 30, "minutos_descanso": 0}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 20, "minutos_ventana": 90}),
])
def test_acepta_reglas_con_los_parametros_de_su_tipo(tipo, parametros):
    insertar_regla(tipo, **parametros)

    assert column("SELECT tipo_regla FROM regla") == {tipo}


@pytest.mark.parametrize("tipo, parametros", [
    ("LONG_SESSION", {"minutos_maximos": 0, "minutos_descanso": 5}),
    ("LONG_SESSION", {"minutos_maximos": 30, "minutos_descanso": -1}),
    ("LONG_SESSION", {"minutos_maximos": 30}),
    ("LONG_SESSION", {"minutos_maximos": 30, "minutos_descanso": 5, "minutos_ventana": 60}),
    ("LONG_SESSION", {"minutos_maximos": 30, "minutos_descanso": 5, "minutos_uso_maximo": 20}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 0, "minutos_ventana": 60}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 20, "minutos_ventana": 0}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 20}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 20, "minutos_ventana": 60, "minutos_maximos": 30}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 20, "minutos_ventana": 60, "minutos_descanso": 5}),
])
def test_rechaza_reglas_con_parametros_faltantes_invalidos_o_de_otro_tipo(tipo, parametros):
    with pytest.raises(DBAPIError, match="regla_parametros_por_tipo"):
        insertar_regla(tipo, **parametros)


def crear_giro(intervencion, numero=1) -> uuid.UUID:
    giro = uuid.uuid4()
    run(
        """INSERT INTO giro_ruleta (giro_ruleta_id, intervencion_id, numero_giro, multiplicador,
               tipo_resultado, minutos_premio, fecha_ocurrencia, fecha_validacion)
           VALUES (:id, :intervencion, :numero, 1, 'TIME_PRIZE', 5, now(), now())""",
        id=giro, intervencion=intervencion, numero=numero,
    )
    return giro


def crear_recompensa(usuario, giro) -> uuid.UUID:
    recompensa = uuid.uuid4()
    run(
        """INSERT INTO recompensa (recompensa_id, usuario_id, operacion_id, giro_ruleta_id, dia_logico, minutos)
           VALUES (:id, :usuario, gen_random_uuid(), :giro, '2026-10-09', 5)""",
        id=recompensa, usuario=usuario, giro=giro,
    )
    return recompensa


def insertar_decision(usuario, intervencion, giro, motivo, recompensa=None):
    run(
        """INSERT INTO decision_recompensa (decision_recompensa_id, usuario_id, intervencion_id,
               giro_ruleta_id, motivo, recompensa_id)
           VALUES (gen_random_uuid(), :usuario, :intervencion, :giro, :motivo, :recompensa)""",
        usuario=usuario, intervencion=intervencion, giro=giro, motivo=motivo, recompensa=recompensa,
    )


@pytest.fixture
def giro_propio():
    usuario = create_user()
    intervencion = create_intervention(usuario)
    return usuario, intervencion, crear_giro(intervencion)


def test_guarda_decisiones_concedidas_y_rechazadas(giro_propio):
    usuario, intervencion, giro = giro_propio
    otro_giro = crear_giro(intervencion, numero=2)

    insertar_decision(usuario, intervencion, giro, "GRANTED", crear_recompensa(usuario, giro))
    insertar_decision(usuario, intervencion, otro_giro, "DAILY_CAP")

    assert column("SELECT motivo FROM decision_recompensa") == {"GRANTED", "DAILY_CAP"}


@pytest.mark.parametrize("motivo, con_recompensa, restriccion", [
    ("GRANTED", False, "decision_recompensa_concedida_con_recompensa"),
    ("DAILY_CAP", True, "decision_recompensa_concedida_con_recompensa"),
    ("OTRO", False, "decision_recompensa_motivo_check"),
])
def test_rechaza_decisiones_incoherentes(giro_propio, motivo, con_recompensa, restriccion):
    usuario, intervencion, giro = giro_propio
    recompensa = crear_recompensa(usuario, giro) if con_recompensa else None

    with pytest.raises(DBAPIError, match=restriccion):
        insertar_decision(usuario, intervencion, giro, motivo, recompensa)


def test_un_giro_tiene_una_sola_decision(giro_propio):
    usuario, intervencion, giro = giro_propio
    insertar_decision(usuario, intervencion, giro, "DAILY_CAP")

    with pytest.raises(DBAPIError, match="decision_recompensa_giro_ruleta_id_key"):
        insertar_decision(usuario, intervencion, giro, "NOT_ELIGIBLE")


def test_la_decision_exige_exactamente_un_origen(giro_propio):
    usuario, intervencion, _ = giro_propio

    with pytest.raises(DBAPIError, match="decision_recompensa_un_origen"):
        insertar_decision(usuario, intervencion, None, "DAILY_CAP")


def test_la_intervencion_debe_ser_de_la_misma_persona(giro_propio):
    _, intervencion, giro = giro_propio

    with pytest.raises(DBAPIError, match="decision_recompensa_intervencion_id_usuario_id_fkey"):
        insertar_decision(create_user(), intervencion, giro, "DAILY_CAP")
