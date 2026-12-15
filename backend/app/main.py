from fastapi import FastAPI

from app.modules.accounts.api.router import router as accounts_router
from app.modules.accounts.api.profile_router import router as profile_router
from app.modules.contexts.api.router import router as contexts_router
from app.modules.exercises.api.router import router as exercises_router
from app.modules.gamification.api.router import router as gamification_router
from app.modules.health.api import router as health_router
from app.modules.pauses.api.router import router as pauses_router
from app.modules.privacy.api.router import router as privacy_router
from app.modules.usage.api.router import router as usage_router
from app.shared.error_handlers import install_error_handlers

API_PREFIX = "/api/v1"

app = FastAPI(title="MoveOut API", version="1.0")
install_error_handlers(app)
app.include_router(health_router)  # /health va en la raíz
app.include_router(accounts_router, prefix=API_PREFIX)
app.include_router(profile_router, prefix=API_PREFIX)
app.include_router(contexts_router, prefix=API_PREFIX)
app.include_router(exercises_router, prefix=API_PREFIX)
app.include_router(gamification_router, prefix=API_PREFIX)
app.include_router(pauses_router, prefix=API_PREFIX)
app.include_router(privacy_router, prefix=API_PREFIX)
app.include_router(usage_router, prefix=API_PREFIX)
