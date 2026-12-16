from conftest import run
from fastapi.testclient import TestClient

from app.main import app

URL = "/api/v1/privacy/notices"


def sembrar_terminos(version="1.0", texto="Condiciones de uso", publicacion="2026-01-01T00:00:00Z"):
    run(
        "INSERT INTO version_terminos (version_terminos, texto, fecha_publicacion) "
        "VALUES (:v, :t, :pub)",
        v=version, t=texto, pub=publicacion,
    )


def sembrar_finalidad(
    codigo="LOCATION",
    version="1",
    *,
    texto="Activación opcional de contextos",
    opcional=True,
    duracion="Hasta eliminar contexto",
    divulgacion=None,
    tipos=(),
    publicacion="2026-01-01T00:00:00Z",
):
    run(
        "INSERT INTO finalidad (codigo_finalidad, opcional) VALUES (:c, :o) ON CONFLICT DO NOTHING",
        c=codigo, o=opcional,
    )
    run(
        "INSERT INTO finalidad_version (codigo_finalidad, version_texto, texto, duracion, "
        "       divulgacion_terceros, fecha_publicacion) "
        "VALUES (:c, :v, :t, :d, :div, :pub)",
        c=codigo, v=version, t=texto, d=duracion, div=divulgacion, pub=publicacion,
    )
    for tipo in tipos:
        run(
            "INSERT INTO finalidad_version_tipo_dato (codigo_finalidad, version_texto, tipo_dato) "
            "VALUES (:c, :v, :tipo)",
            c=codigo, v=version, tipo=tipo,
        )


def test_devuelve_terminos_y_finalidades():
    sembrar_terminos()
    sembrar_finalidad(tipos=("coordenadas de contexto",))

    respuesta = TestClient(app).get(URL)

    assert respuesta.status_code == 200
    datos = respuesta.json()["data"]
    assert datos["terms"] == {"version": "1.0", "text": "Condiciones de uso"}
    assert datos["purposes"] == [
        {
            "code": "LOCATION",
            "version": "1",
            "text": "Activación opcional de contextos",
            "optional": True,
            "data_types": ["coordenadas de contexto"],
            "duration": "Hasta eliminar contexto",
            "third_party_disclosure": None,
        }
    ]


def test_devuelve_la_version_mas_reciente_de_cada_finalidad():
    sembrar_terminos()
    sembrar_finalidad(version="1", texto="Antigua", publicacion="2026-01-01T00:00:00Z")
    sembrar_finalidad(version="2", texto="Reciente", publicacion="2026-02-01T00:00:00Z")

    datos = TestClient(app).get(URL).json()["data"]

    assert [p["version"] for p in datos["purposes"]] == ["2"]
    assert datos["purposes"][0]["text"] == "Reciente"


def test_ordena_las_finalidades_por_codigo():
    sembrar_terminos()
    sembrar_finalidad(codigo="UBICACION", version="1")
    sembrar_finalidad(codigo="USO", version="1")

    datos = TestClient(app).get(URL).json()["data"]

    assert [p["code"] for p in datos["purposes"]] == ["UBICACION", "USO"]


def test_sin_datos_devuelve_terms_nulo_y_sin_finalidades():
    datos = TestClient(app).get(URL).json()["data"]

    assert datos["terms"] is None
    assert datos["purposes"] == []


def test_es_publico_sin_autenticacion():
    assert TestClient(app).get(URL).status_code == 200
