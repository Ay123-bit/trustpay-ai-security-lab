from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock

from fastapi.testclient import TestClient

from app import main
from app.models import Summary


def sign_in(client, name='alice'):
    response = client.post('/auth/login', json={'username': name, 'password': 'DemoPass123!'})
    assert response.status_code == 200
    return {'Authorization': 'Bearer ' + response.json()['access_token']}


def test_ai_rate_limit_is_per_user(tmp_path):
    with TestClient(main.create_app(str(tmp_path / 'lab.sqlite3'))) as client:
        alice = sign_in(client)
        bob = sign_in(client, 'bob')
        for _ in range(10):
            assert client.post('/cases/201/summary', headers=alice).status_code == 200
        assert client.post('/cases/201/summary', headers=alice).status_code == 429
        assert client.post('/cases/202/summary', headers=bob).status_code == 200
        assert client.post('/cases/202/summary', headers=alice).status_code == 404


def test_ai_concurrency_limit_releases_slots(tmp_path, monkeypatch):
    entered, release = Event(), Event()
    lock = Lock()
    count = 0

    def blocked_summary(context):
        nonlocal count
        with lock:
            count += 1
            if count == 2:
                entered.set()
        if not release.wait(15):
            raise RuntimeError('Test timed out')
        return Summary(category='refund', summary='Synthetic review.')

    monkeypatch.setattr(main, 'summarize', blocked_summary)
    with TestClient(main.create_app(str(tmp_path / 'lab.sqlite3'))) as client:
        headers = sign_in(client)
        def request_summary():
            return client.post('/cases/201/summary', headers=headers).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(request_summary)
            second = pool.submit(request_summary)
            try:
                assert entered.wait(10)
                assert request_summary() == 503
            finally:
                release.set()
            assert first.result() == 200
            assert second.result() == 200
        assert request_summary() == 200
