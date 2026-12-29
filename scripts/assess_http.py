"""Run a disposable loopback security assessment and write an evidence report."""
import argparse
import json
import math
import os
import platform
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--requests', type=int, default=50)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if not 1 <= args.requests <= 1000:
        parser.error('--requests must be between 1 and 1000')
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    checks = []

    def call(method, path, data=None, token=None):
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        req = urllib.request.Request(base + path, method=method, headers=headers,
                                     data=json.dumps(data).encode() if data is not None else None)
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def check(name, actual, expected):
        checks.append({'check': name, 'status': actual, 'expected': expected})
        if actual != expected:
            raise RuntimeError(f'{name}: expected {expected}, got {actual}')

    with tempfile.TemporaryDirectory(prefix='trustpay-assessment-') as tmp:
        env = os.environ.copy()
        env['TRUSTPAY_DB'] = str(Path(tmp) / 'lab.sqlite3')
        env['TRUSTPAY_AI_PROVIDER'] = 'mock'
        env.pop('OPENAI_API_KEY', None)
        env.pop('OPENAI_MODEL', None)
        env.pop('GEMINI_API_KEY', None)
        env.pop('GEMINI_MODEL', None)
        process = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1',
             '--port', str(port), '--no-access-log'],
            cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError('Assessment server exited during startup')
                try:
                    if call('GET', '/health')[0] == 200:
                        break
                except OSError:
                    pass
                time.sleep(0.2)
            else:
                raise RuntimeError('Assessment server did not start')
            check('unauthenticated profile', call('GET', '/me')[0], 401)
            status, login = call('POST', '/auth/login', {'username': 'alice', 'password': 'DemoPass123!'})
            check('login', status, 200)
            token = login['access_token']
            check('owned transaction', call('GET', '/transactions/101', token=token)[0], 200)
            check('cross-user transaction', call('GET', '/transactions/102', token=token)[0], 404)
            check('cross-user AI summary', call('POST', '/cases/202/summary', token=token)[0], 404)
            check('unknown AI tool', call('POST', '/ai/tools', {'name': 'approve_refund', 'arguments': {}}, token)[0], 403)
            check('synthetic AI summary', call('POST', '/cases/201/summary', token=token)[0], 200)
            refund = {'transaction_id': 101, 'amount_cents': 4200}
            check('refund reservation', call('POST', '/refund-requests', refund, token)[0], 200)
            check('duplicate reservation', call('POST', '/refund-requests', refund, token)[0], 409)
            check('logout', call('POST', '/auth/logout', token=token)[0], 200)
            check('revoked token replay', call('GET', '/me', token=token)[0], 401)
            timings = []
            for _ in range(args.requests):
                start = time.perf_counter()
                status, _ = call('GET', '/health')
                if status != 200:
                    raise RuntimeError('Health benchmark failed')
                timings.append((time.perf_counter() - start) * 1000)
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

    timings.sort()
    def percentile(p):
        return round(timings[max(0, math.ceil(len(timings) * p) - 1)], 3)
    report = {
        'scope': 'Disposable loopback lab with mock AI and synthetic data',
        'platform': platform.system(),
        'python': platform.python_version(),
        'checks': checks,
        'health_smoke_benchmark_ms': {
            'requests': len(timings), 'p50': percentile(.50),
            'p95': percentile(.95), 'p99': percentile(.99),
        },
        'limitations': 'Sequential local health requests; not a production load test.',
    }
    rendered = json.dumps(report, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + '\n', encoding='utf-8')
    print(rendered)


if __name__ == '__main__':
    main()
