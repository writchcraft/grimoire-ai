from fastapi.testclient import TestClient

from app.main import create_app


def test_version_switch_and_restart(settings, provider):
    path = "/api/documents"

    def check(client, active, excluded):
        hits = client.app.state.storage.semantic_search([1, 0, 0], 1, 0, "monitor")
        assert [hit.document_id for hit in hits] == [active]
        assert not client.get("/api/search", params={"service": "monitor", "q": excluded}).json()[
            "chunks"
        ]

    with TestClient(create_app(settings, provider, provider), base_url="http://localhost") as c:

        def add(port, service="monitor"):
            return c.post(
                path + "/ingest",
                json=dict(
                    filename="monitor.md", service=service, content=f"Grafana endpoint port {port}"
                ),
            ).json()["id"]

        old = add(3000)
        new = add(4000)
        add(5000, "other")
        assert add(3000) == old
        check(c, new, "3000")
        assert sum(r["current"] for r in c.get(path).json()) == 2
        assert c.post(f"{path}/{old}/activate").is_success
        check(c, old, "4000")
    with TestClient(create_app(settings, provider, provider), base_url="http://localhost") as c:
        check(c, old, "4000")
        assert c.delete(f"{path}/{old}").is_success
        check(c, new, "3000")
        assert c.post(f"{path}/{old}/activate").status_code == 404
