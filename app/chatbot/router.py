from fastapi import APIRouter, Depends

from app.chatbot.client import LLMClient
from app.chatbot.schemas import ChatRequest, ChatResponse
from app.chatbot.service import ChatbotService
from app.core.config import Settings, get_settings

router = APIRouter(prefix="/chatbot", tags=["Chatbot"])


def get_chatbot_service(settings: Settings = Depends(get_settings)) -> ChatbotService:
    """Build the service with its LLM client (dependency injection)."""
    return ChatbotService(LLMClient(settings))


@router.post("", response_model=ChatResponse)
def ask_chatbot(data: ChatRequest, service: ChatbotService = Depends(get_chatbot_service)):
    """Poser une question au chatbot du support client."""
    return service.ask(data)