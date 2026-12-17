import uuid

from sqlalchemy import text

from conftest import client_for, create_context, create_exercise, create_user, run
from app.modules.exercises.api.dependencies import get_catalog_service, get_preference_service
from app.shared.database import SessionLocal


def names(response) -> list[str]:
    return [item["name"] for item in response.json()["data"]]


def test_lista_solo_ejercicios_publicados_con_el_formato_del_contrato(client):
    create_exercise("Cuello")
    create_exercise("Borrador", published=False)

    response = client.get("/api/v1/exercises")

    assert response.status_code == 200
    assert names(response) == ["Cuello"]
    exercise = response.json()["data"][0]
    assert exercise["estimated_duration_seconds"] == 20
    assert exercise["safety"]["reviewed"] is True
    assert exercise["safety"]["stop_if"] == ["Texto"]
    assert response.json()["pagination"] == {"next_cursor": None, "has_more": False}


def test_pagina_con_cursor(client):
    for name in ("A", "B", "C"):
        create_exercise(name)

    first = client.get("/api/v1/exercises", params={"limit": 2})
    cursor = first.json()["pagination"]["next_cursor"]
    second = client.get("/api/v1/exercises", params={"limit": 2, "cursor": cursor})

    assert names(first) == ["A", "B"]
    assert names(second) == ["C"]
    assert second.json()["pagination"]["has_more"] is False


def test_cursor_invalido(client):
    response = client.get("/api/v1/exercises", params={"cursor": "no-es-un-cursor"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CURSOR"


def test_filtra_por_dificultad_y_contexto(client, user_id):
    create_exercise("Facil", difficulty=1)
    create_exercise("Dificil", difficulty=3)
    stretch_context = create_context(user_id, "ESTIRAMIENTO")
    walk_context = create_context(user_id, "CAMINATA")

    hard = client.get("/api/v1/exercises", params={"difficulty": 3})
    compatible = client.get("/api/v1/exercises", params={"context_id": str(stretch_context)})
    incompatible = client.get("/api/v1/exercises", params={"context_id": str(walk_context)})

    assert names(hard) == ["Dificil"]
    assert names(compatible) == ["Dificil", "Facil"]
    assert compatible.json()["data"][0]["compatible_context_ids"] == [str(stretch_context)]
    assert names(incompatible) == []


def test_no_acepta_el_contexto_de_otra_persona(client):
    foreign = create_context(create_user())

    response = client.get("/api/v1/exercises", params={"context_id": str(foreign)})

    assert response.status_code == 422


def test_detalle_sin_preferencia(client):
    exercise_id = create_exercise("Cuello")

    data = client.get(f"/api/v1/exercises/{exercise_id}").json()["data"]

    assert data["preference"] is None
    assert data["effective_configuration"]["repetitions"] == 5
    assert data["constraints"]["min_active_seconds"] is None


def test_detalle_de_borrador_o_inexistente_es_404(client):
    draft = create_exercise("Borrador", published=False)

    for exercise_id in (draft, uuid.uuid4()):
        response = client.get(f"/api/v1/exercises/{exercise_id}")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"


def body(**changes) -> dict:
    return {
        "sets": 2,
        "active_seconds": None,
        "rest_seconds": 10,
        "allowed_context_ids": [],
        "excluded": False,
    } | changes


def put(client, exercise_id, version: int, payload: dict):
    url = f"/api/v1/me/exercise-preferences/{exercise_id}"
    return client.put(url, json=payload, headers={"If-Match": f'"{version}"'})


def test_preferencia_inicial_tiene_version_cero(client):
    exercise_id = create_exercise("Cuello")

    response = client.get(f"/api/v1/me/exercise-preferences/{exercise_id}")

    assert response.headers["ETag"] == '"0"'
    assert response.json()["data"]["version"] == 0
    assert response.json()["data"]["updated_at"] is None


def test_guarda_y_actualiza_la_preferencia(client, user_id):
    exercise_id = create_exercise("Cuello")
    context_id = str(create_context(user_id))

    created = put(client, exercise_id, 0, body(allowed_context_ids=[context_id]))
    updated = put(client, exercise_id, 1, body(sets=3))

    assert created.status_code == 200
    assert created.json()["data"]["version"] == 1
    assert created.json()["data"]["allowed_context_ids"] == [context_id]
    # 3 series x (5 rep x 4 s) + 2 descansos x 10 s
    assert updated.json()["data"]["estimated_duration_seconds"] == 80
    assert updated.json()["data"]["version"] == 2
    assert updated.json()["data"]["allowed_context_ids"] == []
    assert updated.headers["ETag"] == '"2"'


def version_de_configuracion(user_id) -> int:
    with SessionLocal() as session:
        return session.scalar(
            text("SELECT version_configuracion FROM version_configuracion_usuario WHERE usuario_id = :id"),
            {"id": user_id},
        )


def test_guardar_una_preferencia_sube_la_version_de_configuracion(client, user_id):
    exercise_id = create_exercise("Cuello")

    put(client, exercise_id, 0, body())
    primera = version_de_configuracion(user_id)
    put(client, exercise_id, 1, body(sets=3))

    assert version_de_configuracion(user_id) == primera + 1


def test_una_preferencia_rechazada_no_sube_la_version_de_configuracion(client, user_id):
    exercise_id = create_exercise("Cuello")
    put(client, exercise_id, 0, body())
    antes = version_de_configuracion(user_id)

    desactualizada = put(client, exercise_id, 0, body(sets=3))

    assert desactualizada.status_code == 412
    assert version_de_configuracion(user_id) == antes


def test_version_antigua_responde_412_y_no_cambia_nada(client):
    exercise_id = create_exercise("Cuello")
    put(client, exercise_id, 0, body(sets=2))

    for stale in (0, 7):
        response = put(client, exercise_id, stale, body(sets=9))
        assert response.status_code == 412
        assert response.json()["error"]["code"] == "VERSION_CONFLICT"

    current = client.get(f"/api/v1/me/exercise-preferences/{exercise_id}").json()["data"]
    assert (current["sets"], current["version"]) == (2, 1)


def test_valida_los_valores_segun_el_tipo_de_ejercicio(client):
    by_reps = create_exercise("Repeticiones")
    timed = create_exercise("Tiempo", repetitions=None, active_seconds=30)
    foreign = str(create_context(create_user()))

    cases = [
        (by_reps, body(sets=0)),
        (by_reps, body(rest_seconds=-1)),
        (by_reps, body(active_seconds=30)),
        (timed, body(active_seconds=None)),
        (by_reps, body(allowed_context_ids=[foreign])),
    ]
    for exercise_id, payload in cases:
        response = put(client, exercise_id, 0, payload)
        assert response.status_code == 422, payload
        assert response.json()["error"]["details"]
    assert put(client, timed, 0, body(active_seconds=30)).status_code == 200


def test_if_match_es_obligatorio(client):
    exercise_id = create_exercise("Cuello")

    response = client.put(f"/api/v1/me/exercise-preferences/{exercise_id}", json=body())

    assert response.status_code == 422


def test_excluir_y_reactivar(client):
    exercise_id = create_exercise("Cuello")

    put(client, exercise_id, 0, body(excluded=True))
    available = client.get("/api/v1/exercises")
    excluded = client.get("/api/v1/exercises", params={"excluded": True})
    detail = client.get(f"/api/v1/exercises/{exercise_id}")
    put(client, exercise_id, 1, body(excluded=False))

    assert names(available) == []
    assert names(excluded) == ["Cuello"]
    assert detail.status_code == 200
    assert names(client.get("/api/v1/exercises")) == ["Cuello"]


def test_cada_persona_ve_sus_propias_exclusiones(client):
    exercise_id = create_exercise("Cuello")
    put(client, exercise_id, 0, body(excluded=True))

    other = client_for(create_user())

    assert names(other.get("/api/v1/exercises")) == ["Cuello"]


def test_no_convierte_texto_ni_numeros_a_otro_tipo(client):
    exercise_id = create_exercise("Cuello")

    for payload in (body(sets="2"), body(sets=2.0), body(rest_seconds=True), body(excluded=0)):
        assert put(client, exercise_id, 0, payload).status_code == 422, payload


def saved_preferences(user_id) -> list[tuple[str, int, list[str]]]:
    with SessionLocal() as session:
        service = get_preference_service(session, get_catalog_service(session))
        return [
            (exercise.name, preference.values.sets, [str(c) for c in preference.values.allowed_context_ids])
            for exercise, preference in service.list_saved(user_id)
        ]


def test_lista_todas_las_preferencias_guardadas_de_la_persona(client, user_id):
    cuello, hombros = create_exercise("Cuello"), create_exercise("Hombros")
    create_exercise("Sin preferencia")
    context_id = str(create_context(user_id))
    put(client, cuello, 0, body(sets=3, allowed_context_ids=[context_id]))
    put(client, hombros, 0, body())
    other = create_user()
    put(client_for(other), cuello, 0, body(sets=4))

    assert sorted(saved_preferences(user_id)) == [("Cuello", 3, [context_id]), ("Hombros", 2, [])]


def test_no_lista_preferencias_de_ejercicios_despublicados(client, user_id):
    exercise_id = create_exercise("Cuello")
    put(client, exercise_id, 0, body())
    run("UPDATE ejercicio SET publicado = false WHERE ejercicio_id = :id", id=exercise_id)

    assert saved_preferences(user_id) == []
