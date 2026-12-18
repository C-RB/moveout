"""Benchmark temporal para H08 (regresión de rendimiento en `uso_en_intervalo`).

NO forma parte de la suite de pytest (nombre sin prefijo `test_`). Mide dos cosas:

1. **Cobertura aislada** (`uso_en_intervalo` puro, sin base de datos): reproduce el
   escenario FREQUENT_USE con historial denso (sesiones de 30 s cada 20 s) y 100
   eventos nuevos de 60 s separados 40 s. Reporta mediana y rango.
2. **Petición completa** (`SincronizarUso.ejecutar`, sin HTTP): siembra por SQL en una
   base descartable `moveout_h08_bench` (se droppea al final) y mide el lote de 100.

Uso:
    cd backend && ../.venv/bin/python tests/benchmark_h08.py
"""
import os
import statistics
import sys
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

# Parte A solo necesita el dominio puro (sin base de datos).
from app.modules.usage.domain.entities import EventoUso  # noqa: E402
from app.modules.usage.domain.evaluacion import inicio_ventana, uso_en_intervalo  # noqa: E402

INICIO = datetime(2026, 10, 9, 15, tzinfo=UTC)
ADMIN_URL = "postgresql+psycopg://moveout:cambiar_esto@127.0.0.1:5436/moveout"
BENCH_DB = "moveout_h08_bench"
BENCH_URL = f"postgresql+psycopg://moveout:cambiar_esto@127.0.0.1:5436/{BENCH_DB}"


def sesion(inicio: datetime, duracion: int, uso: int) -> EventoUso:
    fin = inicio + timedelta(seconds=duracion)
    return EventoUso(uuid.uuid4(), fin, "com.app.ejemplo", inicio, fin, uso, 1, 1, None)


def escenario(n_historicos: int, *, uso_historico: int | None = None) -> tuple[list, list]:
    """Devuelve (historicos, nuevos) del escenario FREQUENT_USE de 24 h.

    Los históricos son de 30 s cada 20 s; por defecto completos (uso=30). Si se pasa
    `uso_historico` distinto de 30 se obtienen sesiones parcialmente utilizadas.
    """
    uso = 30 if uso_historico is None else uso_historico
    desde = INICIO - timedelta(seconds=n_historicos * 20)
    historicos = [
        sesion(desde + timedelta(seconds=i * 20), 30, uso) for i in range(n_historicos)
    ]
    nuevos = [sesion(INICIO + timedelta(seconds=i * 40), 60, 60) for i in range(100)]
    return historicos, nuevos


def medir(funcion, repeticiones: int = 5, calentamiento: int = 1) -> tuple[float, float, float]:
    for _ in range(calentamiento):
        funcion()
    muestras = []
    for _ in range(repeticiones):
        inicio = time.perf_counter()
        funcion()
        muestras.append(time.perf_counter() - inicio)
    return statistics.median(muestras), min(muestras), max(muestras)


def cobertura_lote(historicos: list, nuevos: list) -> float:
    """Tiempo total de evaluar los 100 eventos nuevos contra su historial acumulado."""
    acumulado = list(historicos)
    for evento in nuevos:
        acumulado.append(evento)
        desde = inicio_ventana(evento.occurred_at, 1440)
        uso_en_intervalo(acumulado, desde, evento.occurred_at)


def parte_a() -> None:
    print("=" * 78)
    print("PARTE A — Cobertura aislada (uso_en_intervalo puro, sin base de datos)")
    print("=" * 78)
    for etiqueta, fabrica in [
        ("500  históricas completas", lambda: escenario(500)),
        ("2000 históricas completas", lambda: escenario(2000)),
        ("500  históricas parciales (uso=15 s)", lambda: escenario(500, uso_historico=15)),
        ("2000 históricas parciales (uso=15 s)", lambda: escenario(2000, uso_historico=15)),
        ("2000 mixtas (mitad completas, mitad parciales)", lambda: _escenario_mixto(2000)),
    ]:
        historicos, nuevos = fabrica()
        mediana, minimo, maximo = medir(lambda: cobertura_lote(historicos, nuevos))
        print(f"{etiqueta:46s} mediana={mediana * 1000:8.1f} ms  rango=[{minimo * 1000:.1f}, {maximo * 1000:.1f}] ms")


def _escenario_mixto(n_historicos: int) -> tuple[list, list]:
    desde = INICIO - timedelta(seconds=n_historicos * 20)
    historicos = []
    for i in range(n_historicos):
        uso = 30 if i % 2 == 0 else 15
        historicos.append(sesion(desde + timedelta(seconds=i * 20), 30, uso))
    nuevos = [sesion(INICIO + timedelta(seconds=i * 40), 60, 60) for i in range(100)]
    return historicos, nuevos


def parte_b() -> None:
    """Petición completa con SincronizarUso.ejecutar sobre una base descartable."""
    print()
    print("=" * 78)
    print("PARTE B — Petición completa (SincronizarUso.ejecutar, base descartable)")
    print("=" * 78)

    from sqlalchemy import create_engine, text

    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as conexion:
        conexion.execute(text(f"DROP DATABASE IF EXISTS {BENCH_DB} WITH (FORCE)"))
        conexion.execute(text(f"CREATE DATABASE {BENCH_DB}"))

    os.environ["DATABASE_URL"] = BENCH_URL
    os.environ.setdefault("JWT_SECRET", "secreto-solo-para-pruebas-de-32-bytes")
    os.environ.setdefault("CURRENT_TERMS_VERSION", "prueba-vigente")

    from alembic import command
    from alembic.config import Config as AlembicConfig

    config = AlembicConfig(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    command.upgrade(config, "head")

    from app.modules.accounts.infrastructure.repositories import SqlConfigurationRepository
    from app.modules.contexts.infrastructure.active_context_repository import SqlActiveContextRepository
    from app.modules.daily_limit.infrastructure.daily_limit_repository import SqlDailyLimitRepository
    from app.modules.rules.infrastructure.rule_repository import SqlRuleRepository
    from app.modules.sync.infrastructure.config_version_repository import SqlConfigVersionRepository
    from app.modules.usage.application.sincronizar_uso import SincronizarUso
    from app.modules.usage.infrastructure.repositorio_lote import RepositorioSqlLoteUso
    from app.shared.database import SessionLocal, engine

    def sembrar(n_historicos: int) -> tuple[uuid.UUID, list]:
        usuario = uuid.uuid4()
        regla = uuid.uuid4()
        with engine.begin() as conexion:
            conexion.execute(text(
                "INSERT INTO usuario (usuario_id, email, password_hash) VALUES (:id, :email, 'x')"
            ), {"id": usuario, "email": f"{usuario}@example.com"})
            conexion.execute(text(
                """INSERT INTO regla (regla_id, usuario_id, tipo_regla, habilitada, minutos_maximos,
                       minutos_descanso, minutos_uso_maximo, minutos_ventana, fecha_eliminacion)
                   VALUES (:id, :usuario, 'FREQUENT_USE', true, NULL, NULL, 20, 1440, NULL)"""
            ), {"id": regla, "usuario": usuario})
            conexion.execute(text(
                "INSERT INTO regla_app (regla_id, paquete_app) VALUES (:regla, 'com.app.ejemplo')"
            ), {"regla": regla})
            desde = INICIO - timedelta(seconds=n_historicos * 20)
            conexion.execute(text(
                """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion,
                          fin_sesion, fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
                   SELECT gen_random_uuid(), :usuario, 'com.app.ejemplo',
                          CAST(:desde AS timestamptz) + i * interval '20 seconds',
                          CAST(:desde AS timestamptz) + i * interval '20 seconds' + interval '30 seconds',
                          CAST(:desde AS timestamptz) + i * interval '20 seconds' + interval '30 seconds',
                          30, 1, 1
                     FROM generate_series(0, :cantidad - 1) i"""
            ), {"usuario": usuario, "desde": desde, "cantidad": n_historicos})
        nuevos = [sesion(INICIO + timedelta(seconds=i * 40), 60, 60) for i in range(100)]
        return usuario, nuevos

    def construir(usuario: uuid.UUID) -> SincronizarUso:
        sesion = SessionLocal()
        return SincronizarUso(
            RepositorioSqlLoteUso(sesion), SqlDailyLimitRepository(sesion), SqlRuleRepository(sesion),
            SqlConfigurationRepository(sesion), SqlConfigVersionRepository(sesion),
            SqlActiveContextRepository(sesion), sesion.commit,
        )

    def limpiar(usuario: uuid.UUID, nuevos: list) -> None:
        # Re-seedea el historial y deja la base lista para la siguiente repetición.
        with engine.begin() as conexion:
            conexion.execute(text(
                "DELETE FROM evento_uso WHERE usuario_id = :usuario AND inicio_sesion >= :desde"
            ), {"usuario": usuario, "desde": INICIO - timedelta(seconds=1)})

    for n_historicos in (500, 2000):
        usuario, nuevos = sembrar(n_historicos)
        sincronizar = construir(usuario)
        # Calentamiento con un lote descartable.
        calentamiento = [sesion(INICIO + timedelta(seconds=i * 40, hours=48), 60, 60) for i in range(3)]
        sincronizar.ejecutar(usuario, calentamiento)
        muestras = []
        for _ in range(5):
            lote = [sesion(INICIO + timedelta(seconds=i * 40), 60, 60) for i in range(100)]
            inicio = time.perf_counter()
            sincronizar.ejecutar(usuario, lote)
            muestras.append(time.perf_counter() - inicio)
            limpiar(usuario, lote)
        mediana = statistics.median(muestras)
        minimo, maximo = min(muestras), max(muestras)
        print(f"{n_historicos:4d} históricas  ejecutar completo  mediana={mediana * 1000:8.1f} ms  "
              f"rango=[{minimo * 1000:.1f}, {maximo * 1000:.1f}] ms")

    engine.dispose()
    admin.dispose()
    with admin.connect() as conexion:
        conexion.execute(text(f"DROP DATABASE IF EXISTS {BENCH_DB} WITH (FORCE)"))
    print(f"Base descartable {BENCH_DB} eliminada.")


if __name__ == "__main__":
    parte_a()
    parte_b()
