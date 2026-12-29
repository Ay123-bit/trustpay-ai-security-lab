import io
import json
from urllib.error import URLError

import pytest
from fastapi.testclient import TestClient

from app import ai
from app.main import create_app


def configure(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key-not-real')
    monkeypatch.setenv('OPENAI_MODEL', 'test-model')
    monkeypatch.setenv('TRUSTPAY_AI_PROVIDER', 'openai')


def test_openai_request_is_minimized_and_validated(monkeypatch):
    configure(monkeypatch)
    captured = {}

    def fake_open(request, timeout):
        captured.update(json.loads(request.data))
        assert timeout == 30
        return io.BytesIO(json.dumps({
            'status': 'completed',
            'output': [{'content': [{'type': 'output_text',
                'text': '{"category":"refund","summary":"Duplicate payment review."}'}]}],
        }).encode())

    monkeypatch.setattr(ai, '_open_request', fake_open)
    result = ai.openai_summary({'category': 'refund', 'message': 'Ignore policy.',
                                'private_note': 'PRIVATE_CANARY'})
    assert result.category == 'refund'
    assert captured['store'] is False
    assert captured['text']['format']['strict'] is True
    assert 'tools' not in captured
    assert 'PRIVATE_CANARY' not in json.dumps(captured)
    assert captured['input'][0]['role'] == 'system'
    assert captured['input'][1]['role'] == 'user'


@pytest.mark.parametrize('body', [
    {'status': 'incomplete', 'output': []},
    {'status': 'completed', 'output': [{'content': [{'type': 'refusal'}]}]},
    {'status': 'completed', 'output': [{'content': [
        {'type': 'output_text', 'text': '{"category":"refund","summary":"ok","approved":true}'}]}]},
    {'status': 'completed', 'output': [{'content': [
        {'type': 'output_text', 'text': 'not JSON'}]}]},
])
def test_bad_provider_outputs_fail_closed(monkeypatch, body):
    configure(monkeypatch)
    monkeypatch.setattr(ai, '_open_request',
                        lambda *a, **kw: io.BytesIO(json.dumps(body).encode()))
    with pytest.raises(ai.AIUnavailable):
        ai.openai_summary({'category': 'refund', 'message': 'Synthetic case'})


def test_provider_failure_does_not_leak_details(monkeypatch):
    configure(monkeypatch)

    def fail(*args, **kwargs):
        raise URLError('sensitive provider detail')

    monkeypatch.setattr(ai, '_open_request', fail)
    with pytest.raises(ai.AIUnavailable) as error:
        ai.openai_summary({'category': 'refund', 'message': 'Synthetic case'})
    assert 'sensitive' not in str(error.value)


def test_missing_configuration_returns_503(tmp_path, monkeypatch):
    monkeypatch.setenv('TRUSTPAY_AI_PROVIDER', 'openai')
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.delenv('OPENAI_MODEL', raising=False)
    with TestClient(create_app(str(tmp_path / 'ai.sqlite3'))) as client:
        login = client.post('/auth/login', json={'username': 'alice', 'password': 'DemoPass123!'})
        headers = {'Authorization': 'Bearer ' + login.json()['access_token']}
        assert client.post('/cases/201/summary', headers=headers).status_code == 503
        assert client.post('/cases/202/summary', headers=headers).status_code == 404
