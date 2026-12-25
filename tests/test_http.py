import time

import pytest
from fastapi.testclient import TestClient

from liubovi.interface.http.app import create_app


@pytest.fixture
def client(settings, outside):
    with TestClient(create_app(settings, outside)) as client:
        yield client


def test_from_onboarding_to_the_first_answer(client):
    assert client.get("/api/profile").json()["code"] == "not_signed_in"
    assert client.get("/api/accounts").json() == {"accounts": [], "current": None}
    body = {"name": "Ciri", "base_language": "en", "levels": {"pl": "A1", "fr": "B2"}}
    assert client.post("/api/accounts", json=body).status_code == 204
    assert client.get("/api/agents").json() == []
    assert len(client.get("/api/agent-templates").json()) == 6
    agent = {
        "name": "Zosia",
        "role": "colleague",
        "language": "pl",
        "personality": "calm",
        "interests": ["chess", " "],
        "goals": "talk about the past",
        "instructions": "use slang",
    }
    created = client.post("/api/agents", json=agent).json()
    assert client.get("/api/agents").json() == [created]
    assert (created["goals"], created["interests"]) == ("talk about the past", ["chess"])

    chat = client.get("/api/conversations").json()[0]["conversation"]
    url = f"/api/conversations/{chat['id']}/messages"
    assert client.post(url, json={"text": "cześć"}).status_code == 202
    for _ in range(100):
        if len(messages := client.get(url).json()) == 2:
            break
        time.sleep(0.01)
    assert messages[1]["text"].startswith("reply")


def test_errors_are_explained(client):
    client.post("/api/accounts", json={"base_language": "en", "levels": {"ru": "A1"}})
    missing = client.get("/api/conversations/nope/messages")
    assert (missing.status_code, missing.json()["code"]) == (404, "not_found")
    assert client.get("/api/dictionary/ru", params={"word": "asdf"}).status_code == 404
    assert client.get("/api/dictionary/de", params={"word": "ja"}).status_code == 422


def test_other_hosts_are_refused(client):
    assert client.get("/api/accounts", headers={"Host": "evil.example"}).status_code == 400


def test_the_page_is_served(client):
    assert "<title>Liubovi" in client.get("/").text


def test_two_accounts_in_one_browser(client):
    def create(language, password=""):
        body = {"name": "Ciri", "base_language": "en", "levels": {language: "A1"}}
        response = client.post("/api/accounts", json=body | {"password": password})
        assert "HttpOnly" in response.headers["set-cookie"]
        assert "SameSite=strict" in response.headers["set-cookie"]
        return client.get("/api/accounts").json()["current"]

    russian, polish = create("ru", "long enough"), create("pl")
    assert client.get("/api/profile").json()["levels"] == {"pl": "A1"}
    wrong = client.post(f"/api/accounts/{russian}/enter", json={"password": "nope"})
    assert (wrong.status_code, wrong.json()["code"]) == (403, "wrong_password")
    assert client.get("/api/accounts").json()["current"] == polish
    client.post(f"/api/accounts/{russian}/enter", json={"password": "long enough"})
    assert client.get("/api/profile").json()["levels"] == {"ru": "A1"}
    assert "hash" not in client.get("/api/accounts").text
    client.post("/api/session/leave")
    assert client.get("/api/conversations").status_code == 401


def test_nothing_but_the_accounts_is_open_to_strangers(client):
    public = {"/api/accounts", "/api/accounts/{account_id}/enter", "/api/session/leave"}
    paths = client.get("/openapi.json").json()["paths"]
    assert len(paths) > 20
    for path, methods in paths.items():
        for method in methods:
            if path not in public:
                assert client.request(method, path, json={}).status_code == 401, (method, path)


def test_a_call(client):
    client.post("/api/accounts", json={"base_language": "en", "levels": {"pl": "A1"}})
    assert client.get("/api/capabilities").json()["call_voices"][0]["name"] == "bossa"
    agent = {
        "name": "Zosia", "role": "colleague", "language": "pl", "personality": "", "interests": [],
    }  # fmt: skip
    client.post("/api/agents", json=agent)
    chat = client.get("/api/conversations").json()[0]["conversation"]
    url = f"/api/conversations/{chat['id']}/call"
    assert client.post(url, json={"offer": "o"}).json() == {"answer": "answer to o"}
    line = client.post(f"{url}/lines", json={"text": "halo", "by_agent": True})
    assert (line.status_code, line.json()["author_name"]) == (201, "Zosia")
