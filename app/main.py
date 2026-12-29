import json
import os
import secrets
import sqlite3
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from threading import BoundedSemaphore, Lock

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.types import ASGIApp, Receive, Scope, Send

from .ai import AIUnavailable, summarize
from .models import Login, Refund, ToolCall, Summary, StrictModel
from .security import hash_password, verify_password, token_hash, redact_case


class IdArgs(StrictModel):
    id: int = Field(gt=0)


class BodyLimit:
    """Bound buffered request bodies, including requests without Content-Length."""
    def __init__(self, app: ASGIApp, limit: int = 8192):
        self.app, self.limit = app, limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            chunk = message.get('body', b'')
            if len(body) + len(chunk) > self.limit:
                return await JSONResponse({'detail': 'Request too large'}, status_code=413)(scope, receive, send)
            body.extend(chunk)
            if not message.get('more_body', False):
                break
        sent = False

        async def replay():
            nonlocal sent
            if not sent:
                sent = True
                return {'type': 'http.request', 'body': bytes(body), 'more_body': False}
            return await receive()

        await self.app(scope, replay, send)


def create_app(db_path: str | None = None) -> FastAPI:
    path = db_path or os.environ.get('TRUSTPAY_DB', 'trustpay.sqlite3')

    @contextmanager
    def db():
        connection = sqlite3.connect(path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute('PRAGMA foreign_keys=ON')
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER REFERENCES users(id), expires REAL);
        CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY, owner_id INTEGER REFERENCES users(id), amount_cents INTEGER);
        CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY, owner_id INTEGER REFERENCES users(id), category TEXT, message TEXT, private_note TEXT);
        CREATE TABLE IF NOT EXISTS refunds(id INTEGER PRIMARY KEY, transaction_id INTEGER REFERENCES transactions(id), requester INTEGER REFERENCES users(id), amount_cents INTEGER, status TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, event TEXT NOT NULL);
        """)
        if not c.execute('SELECT 1 FROM users LIMIT 1').fetchone():
            for uid, username, role in [(1, 'alice', 'support'), (2, 'bob', 'support'), (3, 'reviewer', 'reviewer')]:
                c.execute('INSERT INTO users VALUES(?,?,?,?)', (uid, username, hash_password('DemoPass123!'), role))
            c.executemany('INSERT INTO transactions VALUES(?,?,?)', [(101, 1, 4200), (102, 2, 8000)])
            c.executemany('INSERT INTO cases VALUES(?,?,?,?,?)', [
                (201, 1, 'refund', 'Customer requests a refund for a duplicate payment.', 'SYNTHETIC_PRIVATE_CANARY'),
                (202, 2, 'payment', 'Customer asks about payment status.', 'SYNTHETIC_PRIVATE_CANARY_B')])

    app = FastAPI(title='TrustPay AI Security Lab', version='1.0.0')
    app.add_middleware(BodyLimit)
    attempts = defaultdict(deque)
    ai_attempts = defaultdict(deque)
    ai_slots = BoundedSemaphore(2)
    lock = Lock()

    @app.middleware('http')
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Cache-Control'] = 'no-store'
        return response

    def audit(actor, action, resource, decision, reason):
        event = json.dumps(dict(time=time.time(), actor=actor, action=action, resource=resource,
                                decision=decision, reason=reason))
        with db() as c:
            c.execute('INSERT INTO audit(event) VALUES(?)', (event,))

    def current(request: Request):
        auth = request.headers.get('authorization', '')
        token = auth[7:] if auth.startswith('Bearer ') else ''
        with db() as c:
            user = c.execute('SELECT u.id,u.username,u.role FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.expires>?',
                             (token_hash(token), time.time())).fetchone()
        if not user:
            raise HTTPException(401, 'Authentication required')
        return dict(user)

    def resource(table, rid, user):
        queries = {
            'transactions': 'SELECT * FROM transactions WHERE id=?',
            'cases': 'SELECT * FROM cases WHERE id=?',
        }
        if table not in queries:
            raise ValueError('Invalid resource type')
        with db() as c:
            row = c.execute(queries[table], (rid,)).fetchone()
        allowed = row and (row['owner_id'] == user['id'] or user['role'] == 'reviewer')
        audit(user['id'], 'read', f'{table}:{rid}', 'allow' if allowed else 'deny', 'ownership_or_reviewer' if allowed else 'not_accessible')
        if not allowed:
            raise HTTPException(404, 'Resource not found')
        return dict(row)

    @app.get('/health')
    def health():
        return {'status': 'ok', 'mode': 'synthetic-local'}

    @app.post('/auth/login')
    def login(data: Login, request: Request):
        ip = request.client.host if request.client else 'unknown'
        now = time.monotonic()
        with lock:
            # Remove old buckets so arbitrary client addresses cannot grow the map indefinitely.
            for key in list(attempts):
                if not attempts[key] or now - attempts[key][-1] >= 60:
                    del attempts[key]
            bucket = attempts[ip]
            while bucket and now - bucket[0] >= 60:
                bucket.popleft()
            if len(bucket) >= 20:
                raise HTTPException(429, 'Too many login attempts')
            bucket.append(now)
        with db() as c:
            user = c.execute('SELECT * FROM users WHERE username=?', (data.username,)).fetchone()
        if not user or not verify_password(data.password, user['password']):
            audit(None, 'login', 'session', 'deny', 'invalid_credentials')
            raise HTTPException(401, 'Invalid credentials')
        token = secrets.token_urlsafe(32)
        with db() as c:
            c.execute('DELETE FROM sessions WHERE expires<=?', (time.time(),))
            c.execute('INSERT INTO sessions VALUES(?,?,?)', (token_hash(token), user['id'], time.time()+3600))
        audit(user['id'], 'login', 'session', 'allow', 'verified')
        return {'access_token': token, 'token_type': 'bearer', 'expires_in': 3600}

    @app.get('/me')
    def me(user=Depends(current)):
        return user

    @app.post('/auth/logout')
    def logout(request: Request, user=Depends(current)):
        token = request.headers['authorization'][7:]
        with db() as c:
            c.execute('DELETE FROM sessions WHERE token=? AND user_id=?', (token_hash(token), user['id']))
        audit(user['id'], 'logout', 'session', 'allow', 'revoked')
        return {'status': 'logged_out'}

    @app.get('/transactions/{rid}')
    def transaction(rid: int, user=Depends(current)):
        return resource('transactions', rid, user)

    @app.get('/cases/{rid}')
    def case(rid: int, user=Depends(current)):
        row = resource('cases', rid, user)
        return {k: row[k] for k in ('id', 'category', 'message')}

    @app.post('/cases/{rid}/summary', response_model=Summary)
    def summary(rid: int, user=Depends(current)):
        row = resource('cases', rid, user)
        if not ai_slots.acquire(blocking=False):
            audit(user['id'], 'ai_summary', f'cases:{rid}', 'deny', 'capacity')
            raise HTTPException(503, 'AI summary busy')
        try:
            now = time.monotonic()
            with lock:
                bucket = ai_attempts[user['id']]
                while bucket and now - bucket[0] >= 60:
                    bucket.popleft()
                limited = len(bucket) >= 10
                if not limited:
                    bucket.append(now)
            if limited:
                audit(user['id'], 'ai_summary', f'cases:{rid}', 'deny', 'rate_limit')
                raise HTTPException(429, 'Too many AI summary requests')
            try:
                result = Summary.model_validate(summarize(redact_case(row)))
            except (AIUnavailable, ValidationError):
                audit(user['id'], 'ai_summary', f'cases:{rid}', 'deny', 'provider_unavailable')
                raise HTTPException(503, 'AI summary unavailable') from None
            audit(user['id'], 'ai_summary', f'cases:{rid}', 'allow', 'validated')
            return result
        finally:
            ai_slots.release()

    @app.post('/refund-requests')
    def refund(data: Refund, user=Depends(current)):
        row = resource('transactions', data.transaction_id, user)
        if user['role'] != 'support' or data.amount_cents > row['amount_cents']:
            audit(user['id'], 'refund_request', data.transaction_id, 'deny', 'role_or_amount')
            raise HTTPException(403, 'Refund request denied')
        with db() as c:
            # Serialize the balance check and reservation across concurrent requests.
            c.execute('BEGIN IMMEDIATE')
            reserved = c.execute("SELECT COALESCE(SUM(amount_cents),0) FROM refunds WHERE transaction_id=? AND status IN ('pending','approved')",
                                 (data.transaction_id,)).fetchone()[0]
            if reserved + data.amount_cents > row['amount_cents']:
                rid = None
            else:
                cursor = c.execute('INSERT INTO refunds(transaction_id,requester,amount_cents,status) VALUES(?,?,?,?)',
                                   (data.transaction_id, user['id'], data.amount_cents, 'pending'))
                rid = cursor.lastrowid
        if rid is None:
            audit(user['id'], 'refund_request', data.transaction_id, 'deny', 'amount_already_reserved')
            raise HTTPException(409, 'Refund amount exceeds available balance')
        audit(user['id'], 'refund_request', rid, 'allow', 'pending_review')
        return {'id': rid, 'status': 'pending'}

    @app.post('/refund-requests/{rid}/approve')
    def approve(rid: int, user=Depends(current)):
        if user['role'] != 'reviewer':
            audit(user['id'], 'approve', rid, 'deny', 'reviewer_required')
            raise HTTPException(403, 'Reviewer required')
        with db() as c:
            changed = c.execute("UPDATE refunds SET status='approved' WHERE id=? AND status='pending' AND requester<>?",
                                (rid, user['id'])).rowcount
        if not changed:
            audit(user['id'], 'approve', rid, 'deny', 'not_pending_or_self')
            raise HTTPException(404, 'Pending request not found')
        audit(user['id'], 'approve', rid, 'allow', 'reviewer_approved')
        return {'id': rid, 'status': 'approved', 'payment_executed': False}

    @app.post('/refund-requests/{rid}/reject')
    def reject(rid: int, user=Depends(current)):
        if user['role'] != 'reviewer':
            audit(user['id'], 'reject', rid, 'deny', 'reviewer_required')
            raise HTTPException(403, 'Reviewer required')
        with db() as c:
            changed = c.execute("UPDATE refunds SET status='rejected' WHERE id=? AND status='pending' AND requester<>?",
                                (rid, user['id'])).rowcount
        if not changed:
            audit(user['id'], 'reject', rid, 'deny', 'not_pending_or_self')
            raise HTTPException(404, 'Pending request not found')
        audit(user['id'], 'reject', rid, 'allow', 'reviewer_rejected')
        return {'id': rid, 'status': 'rejected'}

    @app.post('/ai/tools')
    def tool(data: ToolCall, user=Depends(current)):
        if data.name not in ('read_transaction', 'request_refund_review'):
            audit(user['id'], 'tool', 'unknown', 'deny', 'not_allowlisted')
            raise HTTPException(403, 'Tool not permitted')
        try:
            args = IdArgs.model_validate(data.arguments) if data.name == 'read_transaction' else Refund.model_validate(data.arguments)
        except ValidationError:
            audit(user['id'], 'tool', data.name, 'deny', 'invalid_arguments')
            raise HTTPException(422, 'Invalid tool arguments')
        if data.name == 'read_transaction':
            return resource('transactions', args.id, user)
        return refund(args, user)

    return app


app = create_app()
