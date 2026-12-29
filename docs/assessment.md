# Security assessment

## Scope

The assessment covers the fictional local API, synthetic records, session lifecycle, access control, refund reservations and AI output handling. No real payment service or customer data was used.

## Evidence

| Check | Result | Evidence |
|---|---|---|
| Regression suite | 31 passed on Windows, Python 3.12 | Run `python -m pytest -q` |
| HTTP assessment | 11 checks matched expected status codes | [Windows report](evidence/windows-http.json) |
| AI output checks | 6 of 6 passed with the offline mock | [Mock report](evidence/offline-ai.json) |
| Gemini live adapter | One synthetic request returned a schema-valid refund summary | [Sanitized report](evidence/gemini-live.json) |
| Bandit | No medium or high findings at the configured threshold | Run `python -m bandit -r app -ll` |
| Dependency audit | No known vulnerabilities reported for the resolved requirements at assessment time | Run `python -m pip_audit -r requirements.txt --strict` |

The HTTP report includes 25 sequential local health requests. Its latency measurements are a smoke benchmark and depend on the machine. They do not establish production capacity. Bandit reported one low-severity warning in the full scan for the literal bearer token type. It is a protocol label, not a password. The dependency audit is time-sensitive and resolves the declared version ranges.

## Findings and decisions

### Refund over-reservation

The earlier implementation checked each request against the transaction amount independently. Multiple pending requests could exceed that amount. The current implementation serializes the balance check and reservation using a SQLite write transaction. A concurrent regression test expects one accepted request and one conflict. Rejected requests release their reservation. No payment is executed.

### Session revocation

The earlier implementation relied on expiry. Logout now deletes the current session hash. Tests verify that replay fails and that another session remains valid.

### SQL construction

The static scanner flagged a dynamically constructed query even though table names were allowlisted. Queries are now selected from fixed SQL statements and values remain parameterized.

### AI request pressure

The summary endpoint limits requests per user and concurrent provider calls per process. Regression tests verify that one user's limit does not block another user and that capacity is released after a call. Denied and successful requests produce structured audit events without case text.

## Remaining risks

- The lab uses public demo credentials and local HTTP. It must stay on loopback.
- Automated provider tests use simulated responses. One manual Gemini adapter request passed schema validation using an authorized key. This check did not test the full HTTP endpoint or establish resistance to prompt injection. Live evaluation requires an authorized key and may incur cost.
- Free text can contain sensitive data. The adapter only permits synthetic cases and does not provide general-purpose redaction.
- SQLite and in-memory rate limits have limited deployment scope. Production needs a reviewed identity system, TLS, durable monitoring and distributed controls.
- A passing scanner or test suite cannot establish complete security.

## Reproduce

~~~text
python -m pytest -q
python scripts/assess_http.py --requests 50
python scripts/evaluate_ai.py
~~~

For Linux static checks and setup, see [Linux assessment](linux-assessment.md). The CI workflow produces fresh HTTP and mock AI reports on Linux.
