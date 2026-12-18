from bisect import bisect_right
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from fractions import Fraction

from app.modules.usage.domain.entities import EventoUso

MICROSEGUNDO = timedelta(microseconds=1)
INICIO_REPRESENTABLE = datetime.min.replace(tzinfo=UTC)


def inicio_ventana(fin: datetime, minutos: int) -> datetime:
    return fin - min(fin - INICIO_REPRESENTABLE, timedelta(minutes=minutos))


def atribuir(evento: EventoUso, desde: datetime, hasta: datetime) -> Fraction:
    inicio = max(evento.session_started_at, desde)
    fin = min(evento.session_ended_at, hasta)
    if inicio >= fin or not evento.usage_seconds:
        return Fraction(0)
    total = (evento.session_ended_at - evento.session_started_at) // MICROSEGUNDO
    return Fraction(evento.usage_seconds * ((fin - inicio) // MICROSEGUNDO), total)


def uso_en_intervalo(eventos: Iterable[EventoUso], desde: datetime, hasta: datetime) -> tuple[Fraction, bool]:
    """Consumo mínimo demostrable dentro de [desde, hasta), con detección de solape.

    Aplica una vía rápida exacta cuando TODAS las sesiones que aportan restricción
    están completamente utilizadas (sus segundos de uso cubren íntegramente la
    duración): en ese caso el consumo mínimo equivale a la medida de la unión
    temporal de sus intervalos recortados y se calcula con enteros en microsegundos,
    sin construir `Fraction` por sesión. En cualquier otro caso (sesiones parciales
    o mezcla de completas y parciales) se conserva la vía general de cobertura
    mínima con prorrateo exacto.
    """
    eventos = list(eventos)
    intervalos: list[tuple[int, int]] = []  # (inicio_µs, fin_µs) de sesiones completas
    for evento in eventos:
        inicio = max(evento.session_started_at, desde)
        fin = min(evento.session_ended_at, hasta)
        if inicio >= fin or not evento.usage_seconds:
            continue  # Sin solape recortado o sin uso: no aporta restricción.
        total = (evento.session_ended_at - evento.session_started_at) // MICROSEGUNDO
        # Duración cero no puede tener solape; se descarta (nunca se divide por cero).
        if total == 0 or evento.usage_seconds * 1_000_000 != total:
            return uso_en_intervalo_general(eventos, desde, hasta)
        intervalos.append(((inicio - desde) // MICROSEGUNDO, (fin - desde) // MICROSEGUNDO))

    # `solapado` idéntico a la vía general: ordenar por fin y comparar inicio < fin anterior.
    solapado = False
    fin_anterior = 0
    for inicio, fin in sorted(intervalos, key=lambda par: (par[1], par[0])):
        solapado |= inicio < fin_anterior
        fin_anterior = fin

    # Medida de la unión de intervalos semiabiertos [inicio, fin), en microsegundos.
    total = 0
    inicio_activo: int | None = None
    fin_activo: int | None = None
    for inicio, fin in sorted(intervalos):
        if inicio_activo is None:
            inicio_activo, fin_activo = inicio, fin
        elif inicio <= fin_activo:
            fin_activo = max(fin_activo, fin)
        else:
            total += fin_activo - inicio_activo
            inicio_activo, fin_activo = inicio, fin
    if inicio_activo is not None:
        total += fin_activo - inicio_activo

    # Conversión a segundos (Fraction) solo en la frontera, como la vía general.
    return Fraction(total, 1_000_000), solapado


def uso_en_intervalo_general(eventos: Iterable[EventoUso], desde: datetime, hasta: datetime) -> tuple[Fraction, bool]:
    """Vía general exacta: cobertura mínima con prorrateo (fracciones) por sesión.

    Se conserva como referencia para las pruebas de equivalencia; `uso_en_intervalo`
    la invoca cuando hay restricciones parciales o mezcla de completas y parciales.
    """
    restricciones = []
    for evento in eventos:
        segundos = atribuir(evento, desde, hasta)
        if segundos:
            inicio = (max(evento.session_started_at, desde) - desde) // MICROSEGUNDO
            fin = (min(evento.session_ended_at, hasta) - desde) // MICROSEGUNDO
            restricciones.append((fin, inicio, segundos * 1_000_000))

    # Cada segmento guarda su medida acumulada para consultar cobertura sin recorrerlo.
    ocupados: list[tuple[Fraction, int, Fraction]] = []
    total = Fraction(0)
    solapado = False
    fin_anterior = 0
    for fin, inicio, uso in sorted(restricciones):
        solapado |= inicio < fin_anterior
        fin_anterior = fin
        indice = bisect_right(ocupados, inicio, key=lambda segmento: segmento[1])
        anterior = ocupados[indice - 1][2] if indice else 0
        recorte = max(0, inicio - ocupados[indice][0]) if indice < len(ocupados) else 0
        deficit = uso - (total - anterior - recorte)
        if deficit <= 0:
            continue

        total += deficit
        borde = Fraction(fin)
        # Ocupar lo más a la derecha conserva la mayor cobertura para restricciones posteriores.
        while ocupados and borde - ocupados[-1][1] <= deficit:
            izquierda, derecha, _ = ocupados.pop()
            deficit -= borde - derecha
            borde = izquierda
        ocupados.append((borde - deficit, fin, total))
    return total / 1_000_000, solapado


def uso_sesion_larga(
    actual: EventoUso, eventos: Iterable[EventoUso], descanso: int,
) -> tuple[Fraction, bool]:
    grupo = []
    pertenece = False
    fin = INICIO_REPRESENTABLE
    reposo = timedelta(minutes=descanso)
    for evento in sorted(eventos, key=lambda e: (e.session_started_at, e.event_id)):
        if not evento.usage_seconds and evento.event_id != actual.event_id:
            continue
        if evento.session_started_at >= fin and evento.session_started_at - fin >= reposo:
            if pertenece:
                break
            grupo.clear()
        pertenece |= evento.event_id == actual.event_id
        grupo.append(evento)
        fin = max(fin, evento.session_ended_at)
    return uso_en_intervalo(grupo, INICIO_REPRESENTABLE, actual.occurred_at)
