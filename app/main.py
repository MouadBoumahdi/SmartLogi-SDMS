import logging

from fastapi import FastAPI

from app.core.config import get_settings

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

logger.info("Application started (environment: %s)", settings.APP_ENV)