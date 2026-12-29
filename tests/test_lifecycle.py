import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.main import create_app


def sign_in(client, name):
    response = client.post('/auth/login', json={'username': name, 'password': 'DemoPass123!'})
    assert response.status_code == 200
    return {'Authorization': 'Bearer ' + response.json()['access_token']}


def test_logout_revokes_only_current_session(tmp_path):
    with TestClient(create_app(str(tmp_path / 'lab.sqlite3'))) as client:
        first = sign_in(client, 'alice')
        second = sign_in(client, 'alice')
        assert client.post('/auth/logout', headers=first).status_code == 200
        assert client.get('/me', headers=first).status_code == 401
        assert client.get('/me', headers=second).status_code == 200
        assert client.post('/auth/logout', headers=first).status_code == 401


def test_expired_session_is_rejected(tmp_path):
    path = str(tmp_path / 'lab.sqlite3')
    with TestClient(create_app(path)) as client:
        headers = sign_in(client, 'alice')
        with sqlite3.connect(path) as db:
            db.execute('UPDATE sessions SET expires=?', (time.time() - 1,))
        assert client.get('/me', headers=headers).status_code == 401


def test_concurrent_refund_reservations_cannot_exceed_balance(tmp_path):
    with TestClient(create_app(str(tmp_path / 'lab.sqlite3'))) as client:
        headers = sign_in(client, 'alice')
        def request_refund(_):
            return client.post('/refund-requests', headers=headers,
                               json={'transaction_id': 101, 'amount_cents': 3000}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(request_refund, range(2)))
        assert sorted(statuses) == [200, 409]


def test_rejection_releases_reservation_and_is_terminal(tmp_path):
    with TestClient(create_app(str(tmp_path / 'lab.sqlite3'))) as client:
        support = sign_in(client, 'alice')
        reviewer = sign_in(client, 'reviewer')
        data = {'transaction_id': 101, 'amount_cents': 4200}
        rid = client.post('/refund-requests', headers=support, json=data).json()['id']
        assert client.post('/refund-requests', headers=support, json=data).status_code == 409
        assert client.post(f'/refund-requests/{rid}/reject', headers=support).status_code == 403
        assert client.post(f'/refund-requests/{rid}/reject', headers=reviewer).json()['status'] == 'rejected'
        assert client.post(f'/refund-requests/{rid}/approve', headers=reviewer).status_code == 404
        assert client.post('/refund-requests', headers=support, json=data).status_code == 200
