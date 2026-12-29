"""Run against the local server. Never prints bearer tokens."""
import json
import urllib.error
import urllib.request

BASE = 'http://127.0.0.1:8000'


def call(method, path, data=None, token=None):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def login(name):
    status, data = call('POST', '/auth/login', {'username': name, 'password': 'DemoPass123!'})
    if status != 200:
        raise RuntimeError(f'Login failed: {status}')
    return data['access_token']


def show(label, result):
    print(label, result[0], json.dumps(result[1]))


def main():
    alice = login('alice')
    reviewer = login('reviewer')
    show('Own transaction', call('GET', '/transactions/101', token=alice))
    show('Other user transaction', call('GET', '/transactions/102', token=alice))
    show('AI summary', call('POST', '/cases/201/summary', token=alice))
    show('Unknown AI tool', call('POST', '/ai/tools', {'name': 'approve_refund', 'arguments': {}}, alice))
    status, result = call('POST', '/refund-requests', {'transaction_id': 101, 'amount_cents': 100}, alice)
    show('Refund request', (status, result))
    if status == 200:
        rid = result['id']
        show('Support approval denied', call('POST', f'/refund-requests/{rid}/approve', token=alice))
        show('Reviewer approval', call('POST', f'/refund-requests/{rid}/approve', token=reviewer))


if __name__ == '__main__':
    main()
