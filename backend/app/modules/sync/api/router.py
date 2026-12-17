import uuid

from fastapi import APIRouter, Depends

from app.modules.sync.api.dependencies import get_sync_service
from app.modules.sync.api.schemas import SyncStateOut, SyncStateResponse
from app.modules.sync.application.sync_service import SyncService
from app.shared.auth import current_user_id

router = APIRouter()


@router.get("/me/sync-state", response_model=SyncStateResponse)
def get_sync_state(
    user_id: uuid.UUID = Depends(current_user_id),
    service: SyncService = Depends(get_sync_service),
):
    return SyncStateResponse(data=SyncStateOut.from_snapshot(service.snapshot(user_id)))
