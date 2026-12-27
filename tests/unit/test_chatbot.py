"""Unit tests for the chatbot: ChatbotService and LLMClient, without calling the real LLM."""

from unittest.mock import MagicMock

import httpx
import pytest

from app.chatbot.client import LLMClient
from app.chatbot.schemas import ChatRequest
from app.chatbot.service import FEW_SHOT_EXAMPLES, SYSTEM_PROMPT, ChatbotService
from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableException

# --- ChatbotService (the LLM client is a MagicMock) ---


def test_ask_sends_system_prompt_examples_and_question():
    client = MagicMock(spec=LLMClient)
    client.ask.return_value = "Utilisez votre numéro de suivi."

    response = ChatbotService(client).ask(ChatRequest(question="Comment suivre mon colis ?"))

    messages = client.ask.call_args.args[0]
    assert response.reponse == "Utilisez votre numéro de suivi."
    assert messages[0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert messages[1 : 1 + len(FEW_SHOT_EXAMPLES)] == FEW_SHOT_EXAMPLES
    assert messages[-1] == {"role": "user", "content": "Comment suivre mon colis ?"}


# --- LLMClient (httpx.post is replaced by a fake function) ---


@pytest.fixture
def llm_client():
    return LLMClient(get_settings())


def fake_response(status_code: int, json_body) -> httpx.Response:
    request = httpx.Request("POST", "http://llm.test/v1/chat/completions")
    return httpx.Response(status_code, json=json_body, request=request)


def test_llm_client_returns_answer_text(llm_client, monkeypatch):
    body = {"choices": [{"message": {"content": "  Bonjour !  "}}]}
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: fake_response(200, body))

    assert llm_client.ask([{"role": "user", "content": "Salut"}]) == "Bonjour !"


def test_llm_client_sends_bearer_key(llm_client, monkeypatch):
    fake_post = MagicMock(
        return_value=fake_response(200, {"choices": [{"message": {"content": "ok"}}]})
    )
    monkeypatch.setattr(httpx, "post", fake_post)

    llm_client.ask([{"role": "user", "content": "Salut"}])

    headers = fake_post.call_args.kwargs["headers"]
    assert headers["Authorization"].startswith("Bearer ")


def raise_error(error):
    def fake_post(*args, **kwargs):
        raise error

    return fake_post


@pytest.mark.parametrize(
    "error",
    [httpx.ReadTimeout("timeout"), httpx.ConnectError("unreachable")],
)
def test_llm_client_network_errors_give_503(llm_client, monkeypatch, error):
    monkeypatch.setattr(httpx, "post", raise_error(error))

    with pytest.raises(ServiceUnavailableException) as exc_info:
        llm_client.ask([{"role": "user", "content": "Salut"}])

    assert exc_info.value.status_code == 503


def test_llm_client_http_error_gives_503(llm_client, monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: fake_response(401, {}))

    with pytest.raises(ServiceUnavailableException):
        llm_client.ask([{"role": "user", "content": "Salut"}])


def test_llm_client_unexpected_format_gives_503(llm_client, monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: fake_response(200, {"x": 1}))

    with pytest.raises(ServiceUnavailableException):
        llm_client.ask([{"role": "user", "content": "Salut"}])
