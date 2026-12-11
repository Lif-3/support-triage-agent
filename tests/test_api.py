import importlib

from fastapi.testclient import TestClient


def make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "t.db"))
    import app.main as main
    importlib.reload(main)
    return TestClient(main.app)


def test_health(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    assert c.get("/health").json()["ok"]


def test_triage_and_approve_flow(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    r = c.post("/webhook/ticket", json={"subject": "Refund now!!", "body": "Worst service. Refund my $480 or I call my lawyer."})
    assert r.status_code == 200
    body = r.json()
    assert body["triage"]["category"] == "refund"
    assert body["status"] == "needs_approval"
    tid = body["id"]
    assert c.get("/tickets", params={"status": "needs_approval"}).json()[0]["id"] == tid
    assert c.post(f"/tickets/{tid}/approve").json()["status"] == "approved"
    assert c.post(f"/tickets/{tid}/approve").status_code == 409


def test_how_to_auto_replies(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    r = c.post("/webhook/ticket", json={"subject": "How do I add a teammate?", "body": "Where do I invite users?"})
    assert r.json()["status"] == "auto_replied"


def test_rejects_oversized_input(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    r = c.post("/webhook/ticket", json={"subject": "x" * 400, "body": "y"})
    assert r.status_code == 422


def test_model_failure_returns_502(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch)
    import app.main as main

    class Boom:
        name = "boom"

        def triage(self, ticket):
            raise RuntimeError("timeout")

    monkeypatch.setattr(main, "classifier", Boom())
    assert c.post("/webhook/ticket", json={"subject": "a", "body": "b"}).status_code == 502
