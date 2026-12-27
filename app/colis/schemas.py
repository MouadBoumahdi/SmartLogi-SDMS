from datetime import datetime

from pydantic import BaseModel, Field

from app.colis.models import PrioriteColis, StatutColis


class ColisCreate(BaseModel):
    """Data received to create a delivery request."""

    description: str = Field(min_length=1, max_length=255, examples=["Carton de livres"])
    poids: float = Field(gt=0, examples=[2.5], description="Poids en kg")
    priorite: PrioriteColis = PrioriteColis.NORMALE
    ville_destination: str = Field(min_length=1, max_length=100, examples=["Rabat"])
    id_client_expediteur: int = Field(gt=0, examples=[1])
    id_destinataire: int = Field(gt=0, examples=[1])
    id_zone: int = Field(gt=0, examples=[1])


class ColisUpdate(BaseModel):
    """Data received to modify a parcel's information (every field is optional).

    The status and the driver are changed with their own endpoints.
    """

    description: str | None = Field(default=None, min_length=1, max_length=255)
    poids: float | None = Field(default=None, gt=0)
    priorite: PrioriteColis | None = None
    ville_destination: str | None = Field(default=None, min_length=1, max_length=100)
    id_destinataire: int | None = Field(default=None, gt=0)
    id_zone: int | None = Field(default=None, gt=0)


class AffectationRequest(BaseModel):
    """Data received to assign a parcel to a driver."""

    id_livreur: int = Field(gt=0, examples=[1])


class StatutUpdate(BaseModel):
    """Data received to move a parcel to its next status."""

    statut: StatutColis = Field(examples=[StatutColis.COLLECTE])
    commentaire: str | None = Field(default=None, max_length=255)
    preuve_livraison: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Obligatoire pour le statut 'livre' (ex. nom du signataire, URL photo)",
    )


class ColisResponse(BaseModel):
    """Data returned for a parcel."""

    id: int
    description: str
    poids: float
    statut: StatutColis
    priorite: PrioriteColis
    ville_destination: str
    id_livreur: int | None
    id_client_expediteur: int
    id_destinataire: int
    id_zone: int
    date_creation: datetime
    preuve_livraison: str | None


class HistoriqueResponse(BaseModel):
    """Data returned for one history entry."""

    id: int
    id_colis: int
    statut: StatutColis
    date_changement: datetime
    commentaire: str | None


class StatutPublicResponse(BaseModel):
    """Public tracking of a parcel (no account): only these three fields."""

    statut: StatutColis
    derniere_mise_a_jour: datetime
    ville_destination: str


class SuiviResponse(BaseModel):
    """Tracking information returned from a tracking number."""

    numero_suivi: int
    statut: StatutColis
    ville_destination: str
    date_creation: datetime
    historique: list[HistoriqueResponse]
