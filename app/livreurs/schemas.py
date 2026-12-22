from pydantic import BaseModel, Field


class LivreurCreate(BaseModel):
    """Data received to create a delivery driver."""

    nom: str = Field(min_length=1, max_length=100, examples=["El Amrani"])
    prenom: str = Field(min_length=1, max_length=100, examples=["Karim"])
    telephone: str = Field(min_length=6, max_length=20, examples=["0611223344"])
    vehicule: str = Field(min_length=1, max_length=100, examples=["Moto"])
    id_zone: int = Field(gt=0, examples=[1])


class LivreurUpdate(BaseModel):
    """Data received to modify a delivery driver (every field is optional)."""

    nom: str | None = Field(default=None, min_length=1, max_length=100)
    prenom: str | None = Field(default=None, min_length=1, max_length=100)
    telephone: str | None = Field(default=None, min_length=6, max_length=20)
    vehicule: str | None = Field(default=None, min_length=1, max_length=100)
    id_zone: int | None = Field(default=None, gt=0)


class LivreurResponse(BaseModel):
    """Data returned for a delivery driver."""

    id: int
    nom: str
    prenom: str
    telephone: str
    vehicule: str
    id_zone: int
