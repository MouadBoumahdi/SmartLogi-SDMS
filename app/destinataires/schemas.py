from pydantic import BaseModel, EmailStr, Field


class DestinataireCreate(BaseModel):
    """Data received to create a recipient."""

    nom: str = Field(min_length=1, max_length=100, examples=["Bennani"])
    prenom: str = Field(min_length=1, max_length=100, examples=["Youssef"])
    email: EmailStr = Field(max_length=255, examples=["youssef.bennani@example.com"])
    telephone: str = Field(min_length=6, max_length=20, examples=["0698765432"])
    adresse: str = Field(min_length=1, max_length=255, examples=["5 avenue Hassan II, Rabat"])


class DestinataireUpdate(BaseModel):
    """Data received to modify a recipient (every field is optional)."""

    nom: str | None = Field(default=None, min_length=1, max_length=100)
    prenom: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = Field(default=None, max_length=255)
    telephone: str | None = Field(default=None, min_length=6, max_length=20)
    adresse: str | None = Field(default=None, min_length=1, max_length=255)


class DestinataireResponse(BaseModel):
    """Data returned for a recipient."""

    id: int
    nom: str
    prenom: str
    email: str
    telephone: str
    adresse: str
