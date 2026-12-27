from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.auth.models import RoleUtilisateur
from app.clients.schemas import ClientCreate


class RegisterRequest(ClientCreate):
    """Data received to register a sender client: his profile + a password."""

    mot_de_passe: str = Field(min_length=8, max_length=128, examples=["MotDePasse123"])


class AccountCreate(BaseModel):
    """Data received to create a staff account (gestionnaire or livreur)."""

    email: EmailStr = Field(max_length=255, examples=["karim.livreur@smartlogi.ma"])
    mot_de_passe: str = Field(min_length=8, max_length=128, examples=["MotDePasse123"])


class LivreurAccountCreate(AccountCreate):
    """Data received to create the account of an existing driver profile."""

    id_livreur: int = Field(gt=0, examples=[1])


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