import uuid

from fastapi import APIRouter, Depends

from app.modules.delivery.api.dependencies import obtener_servicio_entregas
from app.modules.delivery.api.schemas import EntregaOut, EntregaResponse, EventoEntregaIn
from app.modules.delivery.application.servicio_entregas import ServicioEntregas
from app.shared.auth import current_user_id

router = APIRouter()


@router.post("/interventions/{intervention_id}/delivery-events", response_model=EntregaResponse)
def registrar_evento_entrega(
    intervention_id: uuid.UUID,
    body: EventoEntregaIn,
    usuario_id: uuid.UUID = Depends(current_user_id),
    servicio: ServicioEntregas = Depends(obtener_servicio_entregas),
):
    resultado = servicio.registrar(usuario_id, body.a_evento(intervention_id))
    return EntregaResponse(data=EntregaOut.desde_resultado(resultado))
