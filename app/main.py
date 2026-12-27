import logging

from fastapi import FastAPI

from app.auth.router import router as auth_router
from app.chatbot.router import router as chatbot_router
from app.clients.router import router as clients_router
from app.colis.router import (
    client_colis_router,
    livreur_colis_router,
    public_router,
    suivi_router,
)
from app.colis.router import router as colis_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.destinataires.router import router as destinataires_router
from app.livreurs.router import router as livreurs_router
from app.zones.router import router as zones_router

settings = get_settings()

# Logging: configure the format and level of all log messages, once.
logging.basicConfig(
    level=settings.LOG_LEVEL.upper(),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# The FastAPI application: everything (routes, docs) is attached to it.
app = FastAPI(
    title=settings.APP_NAME,
    description="API REST de gestion des livraisons de colis pour SmartLogi.",
    version="1.0.0",
)

# Global error handlers (404, 409... -> clean JSON responses).
register_exception_handlers(app)

# Modules (each one brings its own routes).
app.include_router(auth_router)
app.include_router(zones_router)
app.include_router(clients_router)
app.include_router(destinataires_router)
app.include_router(livreurs_router)
app.include_router(colis_router)
app.include_router(livreur_colis_router)
app.include_router(client_colis_router)
app.include_router(suivi_router)
app.include_router(public_router)
app.include_router(chatbot_router)

logger.info("Application started (environment: %s)", settings.APP_ENV)