import hashlib
import hmac
import json
import time

import pgserver
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def app(tmp_path, monkeypatch):
    db = pgserver.get_server(tmp_path)
    monkeypatch.setenv("DATABASE_URL", db.get_uri())
    monkeypatch.setenv("WEBHOOK_SECRET", "s")
    monkeypatch.setenv("COOKIE_SECURE", "0")
    from tontine.main import app
    yield app
    db.cleanup()

def test_flow_and_isolation(app):
    with TestClient(app) as owner:
        creds = {"email": "a@x.tg", "password": "long-password"}
        assert owner.post("/api/auth/register", json=creds).status_code == 201
        gid = owner.post("/api/groups", json={"name": "G", "amount": 500}).json()["id"]
        url = f"/api/groups/{gid}"
        mid = owner.post(f"{url}/members", json={"name": "Ama"}).json()["id"]
        raw = json.dumps({"provider_ref": "t1", "member_id": mid,
                          "round": 1, "amount": 500}).encode()
        ts = str(int(time.time()))
        sig = hmac.new(b"s", ts.encode() + b"." + raw, hashlib.sha256).hexdigest()
        headers = {"x-webhook-signature": sig, "x-webhook-timestamp": ts}
        for _ in range(2):
            r = owner.post("/api/payments/webhook", content=raw, headers=headers)
            assert r.status_code == 200
        assert owner.get(url).json()["members"][0]["total"] == 500
        assert owner.post(f"{url}/members", json={"name": "B"}).status_code == 409
        other = TestClient(app)
        other.post("/api/auth/register", json=creds | {"email": "b@x.tg"})
        assert other.get(url).status_code == 404

def test_round_payout_and_login_limit(app):
    with TestClient(app) as c:
        creds = {"email": "c@x.tg", "password": "long-password"}
        c.post("/api/auth/register", json=creds)
        gid = c.post("/api/groups", json={"name": "G", "amount": 500}).json()["id"]
        url = f"/api/groups/{gid}"
        ids = [c.post(f"{url}/members", json={"name": n}).json()["id"] for n in "AB"]
        c.post(f"{url}/members/{ids[0]}/paid")
        assert c.post(f"{url}/payouts").status_code == 409
        c.post(f"{url}/members/{ids[1]}/paid")
        assert c.post(f"{url}/payouts").status_code == 201
        assert c.get(url).json()["beneficiary"] == "B"
        c.post("/api/auth/logout")
        assert c.get(url).status_code == 401
        bad = creds | {"password": "wrong-password"}
        codes = [c.post("/api/auth/login", json=bad).status_code for _ in range(6)]
        assert codes == [401] * 5 + [429]

def test_metrics_exposed(app):
    with TestClient(app) as c:
        c.get("/api/groups")
        body = c.get("/metrics").text
        assert 'http_requests_total{route="/api/groups",status="401"}' in body

def test_assistant_hides_names(app, monkeypatch):
    from tontine.assistant import agent

    sent = []
    replies = [{"parts": [{"functionCall": {"name": "current_round", "id": "1"}}]},
               {"parts": [{"text": "M1 doit encore payer."}]}]
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(agent, "generate",
                        lambda p: (sent.append(json.dumps(p)), replies.pop(0))[1])
    with TestClient(app) as c:
        c.post("/api/auth/register",
               json={"email": "d@x.tg", "password": "long-password"})
        gid = c.post("/api/groups", json={"name": "G", "amount": 500}).json()["id"]
        c.post(f"/api/groups/{gid}/members", json={"name": "Akouvi"})
        r = c.post(f"/api/groups/{gid}/ask", json={"question": "Akouvi a payé ?"})
        assert r.json() == {"answer": "Akouvi doit encore payer."}
        assert not any("Akouvi" in p for p in sent)
