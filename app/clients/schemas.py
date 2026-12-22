from pydantic import BaseModel, EmailStr, Field


class ClientCreate(BaseModel):
    """Data received to create a sender client."""

    nom: str = Field(min_length=1, max_length=100, examples=["Alaoui"])
    prenom: str = Field(min_length=1, max_length=100, examples=["Sara"])
    email: EmailStr = Field(max_length=255, examples=["sara.alaoui@example.com"])
    telephone: str = Field(min_length=6, max_length=20, examples=["0612345678"])
    adresse: str = Field(min_length=1, max_length=255, examples=["12 rue Atlas, Casablanca"])


class ClientUpdate(BaseModel):
    """Data received to modify a client (every field is optional)."""

    nom: str | None = Field(default=None, min_length=1, max_length=100)
    prenom: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = Field(default=None, max_length=255)
    telephone: str | None = Field(default=None, min_length=6, max_length=20)
    adresse: str | None = Field(default=None, min_length=1, max_length=255)


class ClientResponse(BaseModel):
    """Data returned for a client."""

    id: int
    nom: str
    prenom: str
    email: str
    telephone: str
    adresse: str
