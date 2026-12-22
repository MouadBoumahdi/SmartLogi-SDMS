import logging

from app.chatbot.client import LLMClient
from app.chatbot.schemas import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)

# Instructions given to the LLM before every question: its role and what it knows.
SYSTEM_PROMPT = """Tu es l'assistant du support client de SmartLogi, une société de livraison \
de colis à travers le Maroc. Réponds en français, de façon courte, claire et polie.

Ce que tu sais sur SmartLogi :
- Un client expéditeur crée une demande de livraison pour envoyer un colis à un destinataire.
- Chaque colis reçoit un numéro de suivi.
- Le colis passe par ces statuts, dans cet ordre : créé, collecté, en stock, en transit, livré.
- Chaque changement de statut est enregistré dans l'historique du colis.
- Le destinataire peut consulter le statut et l'historique avec le numéro de suivi.
- Le colis est confié à un livreur de la zone de livraison concernée.
- Un colis livré dispose toujours d'une preuve de livraison.
- Un colis a une priorité : basse, normale ou haute.

Règles :
- Réponds uniquement aux questions sur les services et les démarches de livraison SmartLogi.
- Tu n'as pas accès aux données des colis : pour connaître le statut d'un colis, \
indique au client d'utiliser le suivi avec son numéro de suivi.
- N'invente jamais de prix, de délais ou d'informations que tu ne connais pas."""


class ChatbotService:
    """Business logic of the chatbot: builds the conversation and asks the LLM."""

    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def ask(self, data: ChatRequest) -> ChatResponse:
        """Answer one question of a user."""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": data.question},
        ]
        logger.info("Chatbot question received (%s characters)", len(data.question))
        reponse = self.client.ask(messages)
        return ChatResponse(reponse=reponse)