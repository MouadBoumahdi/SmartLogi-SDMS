from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """The question sent by the user to the chatbot."""

    question: str = Field(
        min_length=1,
        max_length=1000,
        examples=["Comment suivre mon colis ?"],
    )


class ChatResponse(BaseModel):
    """The answer returned by the chatbot."""

    reponse: str