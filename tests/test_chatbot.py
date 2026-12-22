"""Chatbot: the real LLM is replaced by a fake one (no network call)."""

import httpx
import pytest

import app.chatbot.client as llm_client


def llm_answer(text):
    """Build a fake LLM function that answers `text` in the OpenAI format."""

    def fake_post(url, json, headers, timeout):
        fake_post.payload = json
        fake_post.headers = headers
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": text}}]},
            request=httpx.Request("POST", url),
        )

    return fake_post


def test_chatbot_returns_llm_answer(client, monkeypatch):
    fake = llm_answer("  Utilisez votre numéro de suivi.  ")
    monkeypatch.setattr(llm_client.httpx, "post", fake)

    response = client.post("/chatbot", json={"question": "Comment suivre mon colis ?"})

    assert response.status_code == 200
    assert response.json() == {"reponse": "Utilisez votre numéro de suivi."}
    roles = [m["role"] for m in fake.payload["messages"]]
    assert roles == ["system", "user"]
    assert fake.payload["messages"][1]["content"] == "Comment suivre mon colis ?"
    assert fake.headers["Authorization"].startswith("Bearer ")


def test_chatbot_empty_question_returns_422(client):
    assert client.post("/chatbot", json={"question": ""}).status_code == 422


def raise_error(error):
    def fake_post(*args, **kwargs):
        raise error

    return fake_post


@pytest.mark.parametrize(
    "fake_post",
    [
        raise_error(httpx.ReadTimeout("timeout")),
        raise_error(httpx.ConnectError("unreachable")),
        lambda url, **kwargs: httpx.Response(500, request=httpx.Request("POST", url)),
        lambda url, **kwargs: httpx.Response(
            200, json={"unexpected": True}, request=httpx.Request("POST", url)
        ),
    ],
    ids=["timeout", "unreachable", "llm-error-500", "bad-format"],
)
def test_chatbot_llm_failure_returns_503(client, monkeypatch, fake_post):
    monkeypatch.setattr(llm_client.httpx, "post", fake_post)
    response = client.post("/chatbot", json={"question": "Bonjour"})
    assert response.status_code == 503
