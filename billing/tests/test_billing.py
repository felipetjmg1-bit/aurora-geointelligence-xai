import json
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from aurora_billing import app as billing

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(billing, "DB_PATH", tmp_path / "billing.sqlite3")
    monkeypatch.setattr(billing, "SERVICE_TOKEN", "test-service-token")
    monkeypatch.setattr(billing, "STRIPE_SECRET_KEY", "sk_test_fake")
    monkeypatch.setattr(billing, "STRIPE_WEBHOOK_SECRET", "whsec_fake")
    monkeypatch.setattr(billing, "SUCCESS_URL", "https://example.test/success")
    monkeypatch.setattr(billing, "CANCEL_URL", "https://example.test/cancel")
    monkeypatch.setenv("AURORA_BILLING_PACKS_JSON", json.dumps({
        "starter": {"price_id": "price_test", "amount_brl_cents": 1500, "credits": 10}
    }))
    return TestClient(billing.APP)

def test_checkout_is_server_priced_and_idempotent(client, monkeypatch):
    calls = []
    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(id="cs_test_1", url="https://checkout.stripe.test/session")
    monkeypatch.setattr(billing.stripe.checkout.Session, "create", create)
    monkeypatch.setattr(billing.stripe.checkout.Session, "retrieve",
                        lambda session_id: SimpleNamespace(url="https://checkout.stripe.test/session"))
    headers = {"Authorization": "Bearer test-service-token"}
    payload = {"user_id": "u-123", "pack_id": "starter", "request_id": "request-0001"}
    first = client.post("/v1/checkout", json=payload, headers=headers)
    second = client.post("/v1/checkout", json=payload, headers=headers)
    assert first.status_code == second.status_code == 200
    assert len(calls) == 1
    assert calls[0]["line_items"] == [{"price": "price_test", "quantity": 1}]
    assert calls[0]["idempotency_key"].startswith("aurora-checkout-")

def test_checkout_requires_internal_auth(client):
    response = client.post("/v1/checkout", json={
        "user_id": "u", "pack_id": "starter", "request_id": "request-0002"
    })
    assert response.status_code == 401

def test_webhook_signature_and_duplicate_fulfillment(client, monkeypatch):
    session = {"id": "cs_test_2", "url": "https://checkout.stripe.test/2",
        "payment_status": "paid", "client_reference_id": None, "amount_total": 1500,
        "currency": "brl", "metadata": {"order_id": "", "user_id": "u-123",
        "pack_id": "starter", "credits": "10"}}
    headers = {"Authorization": "Bearer test-service-token"}
    payload = {"user_id": "u-123", "pack_id": "starter", "request_id": "request-0003"}
    monkeypatch.setattr(billing.stripe.checkout.Session, "create",
        lambda **kw: SimpleNamespace(id="cs_test_2", url="https://checkout.stripe.test/2"))
    created = client.post("/v1/checkout", json=payload, headers=headers)
    assert created.status_code == 200
    session["client_reference_id"] = created.json()["order_id"]
    session["metadata"]["order_id"] = created.json()["order_id"]
    event = {"id": "evt_test_1", "type": "checkout.session.completed",
             "data": {"object": session}}
    monkeypatch.setattr(billing.stripe.Webhook, "construct_event", lambda *args: event)
    response = client.post("/v1/webhooks/stripe", content=b"{}",
                           headers={"stripe-signature": "test"})
    assert response.status_code == 200
    duplicate = client.post("/v1/webhooks/stripe", content=b"{}",
                            headers={"stripe-signature": "test"})
    assert duplicate.json()["duplicate"] is True
    balance = client.get("/v1/balance/u-123", headers=headers)
    assert balance.json()["credits"] == 10


def _seed_credits(user_id="u-credits", credits=20):
    with billing._db() as conn:
        conn.execute(
            """INSERT INTO orders(order_id,user_id,request_id,pack_id,credits,
               amount_total,currency,status,created_at,updated_at)
               VALUES('seed-order',?,'seed-request','starter',?,1000,'brl','paid',1,1)""",
            (user_id, credits),
        )
        conn.execute(
            """INSERT INTO ledger
               (ledger_id,user_id,order_id,credits_delta,reason,created_at)
               VALUES('seed-ledger',?,'seed-order',?,'purchase',1)""",
            (user_id, credits),
        )


def test_consumption_debits_once_and_is_idempotent(client):
    _seed_credits()
    headers = {"Authorization": "Bearer test-service-token"}
    payload = {"user_id": "u-credits", "analysis_id": "analysis-001",
               "credits": 7, "request_id": "consume-request-001"}
    first = client.post("/v1/credits/consume", json=payload, headers=headers)
    retry = client.post("/v1/credits/consume", json=payload, headers=headers)
    assert first.status_code == 200
    assert retry.status_code == 200
    assert retry.json()["status"] == "already_consumed"
    assert client.get("/v1/balance/u-credits", headers=headers).json()["credits"] == 13


def test_consumption_rejects_insufficient_balance(client):
    _seed_credits(credits=2)
    headers = {"Authorization": "Bearer test-service-token"}
    response = client.post("/v1/credits/consume", headers=headers, json={
        "user_id": "u-credits", "analysis_id": "analysis-002",
        "credits": 3, "request_id": "consume-request-002"
    })
    assert response.status_code == 402
    assert client.get("/v1/balance/u-credits", headers=headers).json()["credits"] == 2


def test_consumption_request_id_cannot_be_reused_for_different_analysis(client):
    _seed_credits()
    headers = {"Authorization": "Bearer test-service-token"}
    first = {"user_id": "u-credits", "analysis_id": "analysis-003",
             "credits": 5, "request_id": "consume-request-003"}
    assert client.post("/v1/credits/consume", json=first, headers=headers).status_code == 200
    changed = {**first, "analysis_id": "analysis-other"}
    assert client.post("/v1/credits/consume", json=changed, headers=headers).status_code == 409


def test_failed_analysis_refund_restores_credits_once(client):
    _seed_credits()
    headers = {"Authorization": "Bearer test-service-token"}
    consumed = client.post("/v1/credits/consume", headers=headers, json={
        "user_id": "u-credits", "analysis_id": "analysis-004",
        "credits": 6, "request_id": "consume-request-004"
    })
    assert consumed.status_code == 200
    refund_payload = {"user_id": "u-credits",
                      "operation_id": consumed.json()["operation_id"],
                      "request_id": "refund-request-004"}
    refund = client.post("/v1/credits/refund", headers=headers, json=refund_payload)
    retry = client.post("/v1/credits/refund", headers=headers, json=refund_payload)
    assert refund.status_code == 200
    assert retry.json()["status"] == "already_refunded"
    assert client.get("/v1/balance/u-credits", headers=headers).json()["credits"] == 20
