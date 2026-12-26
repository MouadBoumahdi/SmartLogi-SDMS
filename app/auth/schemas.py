from datetime import datetime

from pydantic import BaseModel, Field

from app.auth.models import RoleUtilisateur
from app.clients.schemas import ClientCreate


class RegisterRequest(ClientCreate):
    """Data received to register a sender client: his profile + a password."""

    mot_de_passe: str = Field(min_length=8, max_length=128, examples=["MotDePasse123"])


class TokenResponse(BaseModel):
    """Data returned by /auth/login (standard OAuth2 format)."""

    access_token: str
    token_type: str = "bearer"


class UtilisateurResponse(BaseModel):
    """Data returned for the connected user (never the password hash)."""

    id: int
    email: str
    role: RoleUtilisateur
    actif: bool
    date_creation: datetime
    id_livreur: int | None
    id_client_expediteur: int | None