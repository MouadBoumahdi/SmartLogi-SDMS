from pydantic import BaseModel, Field

class ZoneCreate(BaseModel):
    """Data received to create a zone"""

    nom: str = Field(min_length=1, max_length=100, examples=["Casablanca Centre"])
    code_postal: str = Field(min_length=1, max_length=10, examples=["20000"])


class ZoneUpdate(BaseModel):
    """Data received to modify a zone (every field is optional)"""

    nom: str | None=Field(default=None, min_length=1, max_length=100)
    code_postal: str | None=Field(default=None, min_length=1, max_length=10)


class ZoneResponse(BaseModel):
    """Data returned for a zone"""

    id: int
    nom: str
    code_postal: str
    