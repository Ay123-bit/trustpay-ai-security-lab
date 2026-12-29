# Linux security assessment

Run only against your own local lab. Start the server on loopback as described in the README. Use synthetic data.

~~~bash
python3 -m pip install -r requirements-security.txt
bash scripts/linux-assessment.sh
python3 -m bandit -r app -ll
ss -ltn
curl -i http://127.0.0.1:8000/health
curl -i http://127.0.0.1:8000/me
python3 scripts/audit.py
~~~

Expect the health endpoint to return 200 and the unauthenticated profile request to return 401. Check that the listener is bound to 127.0.0.1. Review Bandit findings manually and record the command, observed result, impact and remediation. Bandit cannot establish that authorization is correct.

For a review, inspect only your own loopback traffic with an authorized local tool. HTTP is unencrypted in this lab, so avoid real credentials or customer data. Do not scan external systems.

The CI workflow runs tests, a disposable HTTP assessment, offline AI output checks, a medium/high severity Bandit check and a dependency audit on Linux. Reports are available as workflow artifacts. It does not deploy the application. A production deployment review remains a separate task.
