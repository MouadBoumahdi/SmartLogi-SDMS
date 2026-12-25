import logging

import httpx

from app.core.config import Settings
from app.core.exceptions import ServiceUnavailableException

logger = logging.getLogger(__name__)


class LLMClient:
    """Calls the already-deployed LLM through its REST API (OpenAI-compatible format)."""

    def __init__(self, settings: Settings) -> None:
        self.url = settings.LLM_API_URL
        self.api_key = settings.LLM_API_KEY
        self.model = settings.LLM_MODEL
        self.timeout = settings.LLM_TIMEOUT_SECONDS
        self.temperature = settings.LLM_TEMPERATURE 
        
    def ask(self, messages: list[dict[str, str]]) -> str:
        """Send the conversation to the LLM and return the text of its answer."""
        headers = {"Authorization": f"Bearer {self.api_key.get_secret_value()}"}
        payload = {"model": self.model, "messages": messages, "temperature": self.temperature,}

        try:
            response = httpx.post(self.url, json=payload, headers=headers, timeout=self.timeout)
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"].strip()
        except httpx.TimeoutException:
            logger.error("LLM timeout after %s s", self.timeout)
            raise ServiceUnavailableException("Le chatbot met trop de temps à répondre.")
        except httpx.HTTPStatusError as exc:
            logger.error("LLM returned HTTP %s", exc.response.status_code)
            raise ServiceUnavailableException("Le chatbot est momentanément indisponible.")
        except httpx.RequestError as exc:
            logger.error("LLM unreachable: %s", exc.__class__.__name__)
            raise ServiceUnavailableException("Le chatbot est momentanément indisponible.")
        except (KeyError, IndexError, TypeError, ValueError):
            logger.error("LLM answer has an unexpected format")
            raise ServiceUnavailableException("Réponse du chatbot invalide.")