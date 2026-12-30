"""Isolated Stripe Checkout and auditable credit ledger for Aurora GeoIntelligence.

Internal backend only. Never expose its service token or Stripe secret to browsers.
"""
from __future__ import annotations
import hashlib, hmac, json, os, sqlite3, time
from contextlib import contextmanager
from pathlib import Path
from typing import Any
import stripe
from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field

APP = FastAPI(title="Aurora Billing API", version="0.1.0")
DB_PATH = Path(os.getenv("AURORA_BILLING_DB", "aurora_billing.sqlite3"))
SERVICE_TOKEN = os.getenv("AURORA_BILLING_SERVICE_TOKEN", "")
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
SUCCESS_URL = os.getenv("AURORA_BILLING_SUCCESS_URL", "")
CANCEL_URL = os.getenv("AURORA_BILLING_CANCEL_URL", "")
CURRENCY = "brl"

class CheckoutRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=200)
    pack_id: str = Field(min_length=1, max_length=80)
    request_id: str = Field(min_length=8, max_length=200)

def _packs() -> dict[str, dict[str, Any]]:
    try:
        value = json.loads(os.getenv("AURORA_BILLING_PACKS_JSON", "{}"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("AURORA_BILLING_PACKS_JSON must be valid JSON") from exc
    if not isinstance(value, dict):
        raise RuntimeError("Billing catalog must be a JSON object")
    for key, pack in value.items():
        if (not isinstance(pack, dict) or not isinstance(pack.get("price_id"), str)
                or not isinstance(pack.get("credits"), int) or pack["credits"] <= 0):
            raise RuntimeError(f"Invalid billing pack configuration: {key}")
    return value

@contextmanager
def _db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=20, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS orders (
          order_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, request_id TEXT NOT NULL,
          pack_id TEXT NOT NULL, credits INTEGER NOT NULL, amount_total INTEGER NOT NULL,
          currency TEXT NOT NULL, status TEXT NOT NULL, checkout_session_id TEXT UNIQUE,
          created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL,
          UNIQUE(user_id, request_id)
        );
        CREATE TABLE IF NOT EXISTS ledger (
          ledger_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, order_id TEXT NOT NULL,
          credits_delta INTEGER NOT NULL, reason TEXT NOT NULL, created_at INTEGER NOT NULL,
          UNIQUE(order_id, reason), FOREIGN KEY(order_id) REFERENCES orders(order_id)
        );
        CREATE TABLE IF NOT EXISTS webhook_events (
          event_id TEXT PRIMARY KEY, event_type TEXT NOT NULL, processed_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS credit_operations (
          operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, request_id TEXT NOT NULL,
          operation_type TEXT NOT NULL CHECK(operation_type IN ('consume','refund')),
          credits_delta INTEGER NOT NULL, analysis_id TEXT NOT NULL,
          reference_operation_id TEXT, created_at INTEGER NOT NULL,
          UNIQUE(user_id, request_id),
          UNIQUE(user_id, reference_operation_id, operation_type)
        );
        """)
        yield conn
    finally:
        conn.close()

def _authorize(authorization: str | None) -> None:
    if not SERVICE_TOKEN:
        raise HTTPException(503, "Billing service authentication is not configured")
    supplied = authorization.removeprefix("Bearer ") if authorization else ""
    if not hmac.compare_digest(supplied, SERVICE_TOKEN):
        raise HTTPException(401, "Unauthorized")

def _stripe_ready() -> None:
    if not STRIPE_SECRET_KEY:
        raise HTTPException(503, "Stripe secret key is not configured")
    stripe.api_key = STRIPE_SECRET_KEY

@APP.get("/health")
def health():
    return {"status": "ok", "service": "aurora-billing", "mode": "server-side"}

@APP.post("/v1/checkout")
def create_checkout(body: CheckoutRequest, authorization: str | None = Header(default=None)):
    _authorize(authorization)
    _stripe_ready()
    if not SUCCESS_URL or not CANCEL_URL:
        raise HTTPException(503, "Checkout return URLs are not configured")
    pack = _packs().get(body.pack_id)
    if not pack:
        raise HTTPException(404, "Unknown credit pack")
    amount = pack.get("amount_brl_cents")
    if not isinstance(amount, int) or amount <= 0:
        raise HTTPException(503, "Pack price must be configured in BRL cents")
    order_id = hashlib.sha256(f"{body.user_id}:{body.request_id}".encode()).hexdigest()
    now = int(time.time())
    with _db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute("SELECT * FROM orders WHERE user_id=? AND request_id=?",
                                (body.user_id, body.request_id)).fetchone()
        if existing and existing["checkout_session_id"]:
            if (existing["pack_id"] != body.pack_id
                    or existing["credits"] != pack["credits"]
                    or existing["amount_total"] != amount):
                conn.execute("ROLLBACK")
                raise HTTPException(409, "request_id was already used for a different pack")
            conn.execute("COMMIT")
            session = stripe.checkout.Session.retrieve(existing["checkout_session_id"])
            return {"order_id": existing["order_id"], "checkout_url": session.url,
                    "status": existing["status"]}
        if existing:
            if (existing["pack_id"] != body.pack_id
                    or existing["credits"] != pack["credits"]
                    or existing["amount_total"] != amount):
                conn.execute("ROLLBACK")
                raise HTTPException(409, "request_id was already used for a different pack")
            order_id = existing["order_id"]
        else:
            conn.execute("""INSERT INTO orders(order_id,user_id,request_id,pack_id,credits,
                amount_total,currency,status,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,'creating',?,?)""",
                (order_id, body.user_id, body.request_id, body.pack_id,
                 pack["credits"], amount, CURRENCY, now, now))
        conn.execute("COMMIT")
    metadata = {"order_id": order_id, "user_id": body.user_id,
                "pack_id": body.pack_id, "credits": str(pack["credits"])}
    params = {
        "mode": "payment",
        "line_items": [{"price": pack["price_id"], "quantity": 1}],
        "success_url": SUCCESS_URL + ("&" if "?" in SUCCESS_URL else "?")
                       + "session_id={CHECKOUT_SESSION_ID}",
        "cancel_url": CANCEL_URL,
        "client_reference_id": order_id,
        "metadata": metadata,
    }
    try:
        session = stripe.checkout.Session.create(
            **params, idempotency_key=f"aurora-checkout-{order_id}")
    except Exception as exc:
        raise HTTPException(502, "Could not create Stripe Checkout Session") from exc
    with _db() as conn:
        conn.execute("""UPDATE orders SET checkout_session_id=?,status='pending',updated_at=?
                        WHERE order_id=?""", (session.id, int(time.time()), order_id))
    return {"order_id": order_id, "checkout_url": session.url, "status": "pending"}

def _object_dict(obj: Any) -> dict[str, Any]:
    if isinstance(obj, dict):
        return obj
    if hasattr(obj, "to_dict_recursive"):
        return obj.to_dict_recursive()
    return dict(obj)

@APP.post("/v1/webhooks/stripe")
async def stripe_webhook(request: Request, stripe_signature: str | None = Header(default=None)):
    if not STRIPE_WEBHOOK_SECRET:
        raise HTTPException(503, "Stripe webhook secret is not configured")
    try:
        event = stripe.Webhook.construct_event(
            await request.body(), stripe_signature, STRIPE_WEBHOOK_SECRET)
    except Exception as exc:
        raise HTTPException(400, "Invalid Stripe webhook signature or payload") from exc
    data = _object_dict(event)
    event_id, event_type = data["id"], data["type"]
    if event_type not in ("checkout.session.completed",
                          "checkout.session.async_payment_succeeded"):
        return {"received": True, "ignored": True}
    obj = _object_dict(data["data"]["object"])
    if obj.get("payment_status") != "paid":
        return {"received": True, "fulfilled": False, "reason": "payment_not_paid"}
    metadata = obj.get("metadata") or {}
    order_id = metadata.get("order_id")
    if not order_id:
        raise HTTPException(400, "Checkout Session has no Aurora order reference")
    with _db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM webhook_events WHERE event_id=?",
                        (event_id,)).fetchone():
            conn.execute("COMMIT")
            return {"received": True, "duplicate": True}
        order = conn.execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
        if not order:
            conn.execute("ROLLBACK")
            raise HTTPException(409, "Order not found; Stripe should retry this event")
        matches = (
            obj.get("id") == order["checkout_session_id"]
            and obj.get("client_reference_id") == order_id
            and int(obj.get("amount_total") or -1) == order["amount_total"]
            and str(obj.get("currency", "")).lower() == order["currency"]
            and metadata.get("user_id") == order["user_id"]
            and int(metadata.get("credits", -1)) == order["credits"]
            and metadata.get("pack_id") == order["pack_id"]
        )
        if not matches:
            conn.execute("ROLLBACK")
            raise HTTPException(400, "Stripe payment does not match the stored order")
        now = int(time.time())
        if order["status"] != "paid":
            conn.execute("UPDATE orders SET status='paid',updated_at=? WHERE order_id=?",
                         (now, order_id))
            conn.execute("""INSERT OR IGNORE INTO ledger
                (ledger_id,user_id,order_id,credits_delta,reason,created_at)
                VALUES(?,?,?,?,?,?)""",
                (f"purchase:{order_id}", order["user_id"], order_id,
                 order["credits"], "purchase", now))
        conn.execute("INSERT INTO webhook_events VALUES(?,?,?)",
                     (event_id, event_type, now))
        conn.execute("COMMIT")
    return {"received": True, "fulfilled": True, "order_id": order_id}

@APP.get("/v1/balance/{user_id}")
def get_balance(user_id: str, authorization: str | None = Header(default=None)):
    _authorize(authorization)
    with _db() as conn:
        balance = _balance_in_transaction(conn, user_id)
    return {"user_id": user_id, "credits": balance}


class CreditOperationRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=200)
    analysis_id: str = Field(min_length=1, max_length=200)
    credits: int = Field(gt=0, le=1000000)
    request_id: str = Field(min_length=8, max_length=200)


class CreditRefundRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=200)
    operation_id: str = Field(min_length=1, max_length=128)
    request_id: str = Field(min_length=8, max_length=200)


def _balance_in_transaction(conn: sqlite3.Connection, user_id: str) -> int:
    purchased = conn.execute(
        "SELECT COALESCE(SUM(credits_delta),0) FROM ledger WHERE user_id=?",
        (user_id,),
    ).fetchone()[0]
    operations = conn.execute(
        "SELECT COALESCE(SUM(credits_delta),0) FROM credit_operations WHERE user_id=?",
        (user_id,),
    ).fetchone()[0]
    return int(purchased + operations)


@APP.post("/v1/credits/consume")
def consume_credits(body: CreditOperationRequest,
                    authorization: str | None = Header(default=None)):
    """Atomically debit credits before an authenticated analysis is launched."""
    _authorize(authorization)
    operation_id = hashlib.sha256(
        f"consume:{body.user_id}:{body.request_id}".encode()
    ).hexdigest()
    now = int(time.time())
    with _db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute(
            "SELECT * FROM credit_operations WHERE user_id=? AND request_id=?",
            (body.user_id, body.request_id),
        ).fetchone()
        if existing:
            if (existing["operation_type"] != "consume"
                    or existing["analysis_id"] != body.analysis_id
                    or -existing["credits_delta"] != body.credits):
                conn.execute("ROLLBACK")
                raise HTTPException(409, "request_id already used for a different operation")
            conn.execute("COMMIT")
            return {"operation_id": existing["operation_id"], "status": "already_consumed",
                    "credits_charged": body.credits,
                    "balance": _balance_read(body.user_id)}
        balance = _balance_in_transaction(conn, body.user_id)
        if balance < body.credits:
            conn.execute("ROLLBACK")
            raise HTTPException(402, "Insufficient credits")
        conn.execute(
            """INSERT INTO credit_operations
               (operation_id,user_id,request_id,operation_type,credits_delta,
                analysis_id,reference_operation_id,created_at)
               VALUES(?,?,?,'consume',?,?,NULL,?)""",
            (operation_id, body.user_id, body.request_id, -body.credits,
             body.analysis_id, now),
        )
        balance -= body.credits
        conn.execute("COMMIT")
    return {"operation_id": operation_id, "status": "consumed",
            "credits_charged": body.credits, "balance": balance}


def _balance_read(user_id: str) -> int:
    with _db() as conn:
        return _balance_in_transaction(conn, user_id)


@APP.post("/v1/credits/refund")
def refund_credits(body: CreditRefundRequest,
                   authorization: str | None = Header(default=None)):
    """Reverse one prior consumption after the caller confirms analysis failure."""
    _authorize(authorization)
    refund_id = hashlib.sha256(
        f"refund:{body.user_id}:{body.request_id}".encode()
    ).hexdigest()
    now = int(time.time())
    with _db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        existing_request = conn.execute(
            "SELECT * FROM credit_operations WHERE user_id=? AND request_id=?",
            (body.user_id, body.request_id),
        ).fetchone()
        if existing_request:
            if (existing_request["operation_type"] != "refund"
                    or existing_request["reference_operation_id"] != body.operation_id):
                conn.execute("ROLLBACK")
                raise HTTPException(409, "request_id already used for another operation")
            conn.execute("COMMIT")
            return {"operation_id": existing_request["operation_id"],
                    "status": "already_refunded"}
        consumed = conn.execute(
            """SELECT * FROM credit_operations
               WHERE operation_id=? AND user_id=? AND operation_type='consume'""",
            (body.operation_id, body.user_id),
        ).fetchone()
        if not consumed:
            conn.execute("ROLLBACK")
            raise HTTPException(404, "Consumption operation not found")
        prior_refund = conn.execute(
            """SELECT operation_id FROM credit_operations
               WHERE user_id=? AND reference_operation_id=? AND operation_type='refund'""",
            (body.user_id, body.operation_id),
        ).fetchone()
        if prior_refund:
            conn.execute("ROLLBACK")
            raise HTTPException(409, "Consumption was already refunded")
        conn.execute(
            """INSERT INTO credit_operations
               (operation_id,user_id,request_id,operation_type,credits_delta,
                analysis_id,reference_operation_id,created_at)
               VALUES(?,?,?,'refund',?,?,?,?)""",
            (refund_id, body.user_id, body.request_id, consumed["credits_delta"] * -1,
             consumed["analysis_id"], body.operation_id, now),
        )
        balance = _balance_in_transaction(conn, body.user_id)
        conn.execute("COMMIT")
    return {"operation_id": refund_id, "status": "refunded", "balance": balance}
