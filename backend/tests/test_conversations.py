def test_conversations(client):
    path = "/api/conversations"
    turn = dict(question="Grafana port?", answer="3000", mode="knowledge", model="auto")
    key = client.post(path, json=turn).json()["id"]
    url = f"{path}/{key}"
    assert client.post(path, json=dict(turn, thread=key, answer="second")).is_success
    assert client.post(url, json={"title": "   "}).status_code == 422
    assert client.post(url, json={"title": "Grafana"}).is_success
    assert client.get(path).json()[0]["title"] == "Grafana"
    assert [row["answer"] for row in client.get(url).json()] == ["3000", "second"]
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert client.post(path, json=dict(turn, thread=key)).status_code == 404
    assert client.get(path).json() == []


def test_reject_live_sources(client):
    source = dict(
        label="S1",
        id="1",
        document_id="2",
        filename="log",
        source_path="log",
        document_type="log",
        service=None,
        chunk_number=1,
        line_start=1,
        line_end=2,
        text="test",
        score=1,
        evidence_type="live_observation",
    )
    turn = dict(question="Status?", answer="OK", mode="knowledge", model="auto", sources=[source])
    assert client.post("/api/conversations", json=turn).status_code == 422
    source["evidence_type"] = "indexed_documentation"
    key = client.post("/api/conversations", json=turn).json()["id"]
    assert client.get(f"/api/conversations/{key}").json()[0]["sources"][0]["text"] == "test"


def test_saved_chat_survives_app_restart(settings, provider):
    from fastapi.testclient import TestClient

    from app.main import create_app

    path = "/api/conversations"
    turn = dict(question="Port?", answer="3000", mode="general", model="auto")
    with TestClient(
        create_app(settings, provider, provider), base_url="http://localhost"
    ) as client:
        key = client.post(path, json=turn).json()["id"]
    with TestClient(
        create_app(settings, provider, provider), base_url="http://localhost"
    ) as client:
        assert client.get(f"{path}/{key}").json()[0]["answer"] == "3000"
