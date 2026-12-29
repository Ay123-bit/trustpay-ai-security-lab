# TrustPay AI Security Lab

A local, fictional payment-support API for a cybersecurity internship portfolio. Built with Python, FastAPI and SQLite. It demonstrates access control, threat modeling, safe AI integration and security regression tests. It does not connect to PayPal or process real payments.

## Run locally

Requires Python 3.11+ and Git if you want version control. The commands below use your installed Python directly. No virtual environment or activation is required.

Windows PowerShell:

~~~powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Linux or macOS:

~~~bash
python3 -m pip install -r requirements.txt
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Installing directly can affect other projects using the same Python installation. Some Linux distributions restrict system-wide pip installs. If your installation is managed by the operating system, use a separately installed Python or follow your distribution's package guidance.

Open http://127.0.0.1:8000/docs for the interactive API. In another terminal run

~~~text
python scripts/demo.py
python -m pytest -q
~~~

The demo expects the server to be running. Demo users are alice, bob and reviewer. All use the intentionally public local-only password `DemoPass123!`. The first two are support users. The reviewer can inspect cases and approve pending requests. Delete the local `trustpay.sqlite3` file only if you intend to reset all lab data. Stop the server first.

## What to demonstrate

1. Log in as Alice and read transaction 101.
2. Request transaction 102 and observe a 404 because Bob owns it.
3. Summarize case 201. The selected adapter receives only category and message.
4. Submit a refund request. It stays pending until a separate reviewer approves it.
5. Try the AI tool gateway with an unknown tool. Observe a 403.
6. Run the tests and explain the security decisions in plain language.
7. Log out and verify that the revoked token can no longer access the API.
8. Submit a second refund that exceeds the remaining balance. The API returns 409.

## Architecture

~~~text
Client -> FastAPI -> authentication -> resource authorization -> SQLite
                         |                    |
                         |                    +-> audit events
                         +-> case context -> mock or OpenAI -> schema validation
                         +-> tool gateway -> allowlist + validation + permissions
                                                   |
                                             pending review
                                                   |
                                            human reviewer
~~~

The default adapter is deterministic and offline. Optional OpenAI and Gemini adapters generate structured summaries. Neither adapter can execute tools. The tool endpoint accepts proposals as untrusted input and independently enforces permissions. Field allowlisting does not remove secrets embedded in free text. Use synthetic data only.

## Optional live AI integration

The default mock works without a key or network. To opt into the OpenAI Responses API, set the following variables in the terminal that will start the server. Choose a model available to your API project that supports Structured Outputs.

~~~powershell
$env:TRUSTPAY_AI_PROVIDER = 'openai'
$env:OPENAI_MODEL = Read-Host 'Model ID'
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'OpenAI API key' -AsSecureString)).Password
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Stop any existing server first. Requests to the summary endpoint send the synthetic case category and message to OpenAI and may incur API charges. Do not send real customer data or commit keys. The request sets store to false, which does not by itself guarantee zero retention. The adapter rejects incomplete, refused or invalid responses and returns a generic 503. It has no tool access.

To return to offline mode, stop the server and remove the environment variables from that terminal.

~~~powershell
Remove-Item Env:TRUSTPAY_AI_PROVIDER, Env:OPENAI_MODEL, Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
~~~

## Optional Gemini integration

Create a key in [Google AI Studio](https://aistudio.google.com/apikey). Choose a Gemini model ID available to your project that supports structured output. Enter the key locally in PowerShell using the secure prompt below. Do not put it in a file, chat or repository.

~~~powershell
$env:TRUSTPAY_AI_PROVIDER = 'gemini'
$env:GEMINI_MODEL = Read-Host 'Gemini model ID (without models/ prefix)'
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Gemini API key' -AsSecureString)).Password
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Stop an existing server before starting this command. The Gemini adapter sends the synthetic category and message to Google. API usage may incur charges. It validates the response locally and rejects blocked, incomplete or malformed outputs. Live verification requires your own key and has not been performed in the automated suite.

To evaluate six synthetic cases explicitly, run `python scripts/evaluate_ai.py --gemini` in the configured terminal. This makes six API requests and may incur charges. Stop the server and clear the variables when finished.

For a single live verification, set `GEMINI_MODEL` and run `python scripts/verify_gemini.py --live`. If no key is in the environment, the script prompts for it without echoing it. The script reports schema validation or a sanitized HTTP status. This makes one potentially billable request. A 400 can indicate an invalid key or request, 403 indicates an access issue, 404 may indicate an unavailable model, and 429 indicates a quota or rate limit. Check the Google AI Studio project and model settings for details.

~~~powershell
Remove-Item Env:TRUSTPAY_AI_PROVIDER, Env:GEMINI_MODEL, Env:GEMINI_API_KEY -ErrorAction SilentlyContinue
~~~

The automated tests use mocked provider responses and never require a live key. Live API behavior requires a separate manual check with an authorized key.

## Continuous integration and Linux review

GitHub Actions runs the regression suite on Python 3.11 and 3.12, HTTP and offline AI assessments, Bandit and a dependency audit on Linux. See [Linux assessment](docs/linux-assessment.md) for local commands and limitations. The workflow does not deploy the service.

## Security design

- Passwords use salted PBKDF2-HMAC-SHA256. Random bearer tokens are stored as hashes and expire after one hour.
- Server-side ownership and role checks protect resources. Reviewers have broader read access for this fictional workflow.
- SQL values are parameterized. Table names come from a fixed internal allowlist.
- Requests have a body limit. Login has a per-client in-memory rate limit.
- AI summaries allow ten requests per user per minute and at most two concurrent calls per process. Capacity and rate denials are audited.
- Audit records omit passwords, tokens and case text.
- AI output is validated against a bounded schema. The gateway permits only read and pending-review operations.
- Refund approval records a status change only. No money moves.
- Logout revokes the current session. Expired sessions are rejected.
- Refund reservations are checked atomically. Rejected requests release their reservation.

## Verification

~~~text
python -m pytest -q
python scripts/assess_http.py --requests 50
python scripts/evaluate_ai.py
~~~

The HTTP assessment starts a disposable loopback server with a temporary database. The AI evaluation uses the offline mock by default. The optional `--live` flag sends six synthetic cases to OpenAI and can incur charges. Configure the API key and model first.

See [assessment evidence](docs/assessment.md) for results, scope and remaining risks. GitHub Actions runs tests, a Linux HTTP assessment, Bandit and dependency auditing. CI artifacts contain the generated assessment reports.

## Skills mapped to the internship

See [the skills guide](docs/skills.md) for practice tasks and interview explanations. See [the threat model](docs/threat-model.md) and [the communication template](docs/communication.md) for review artifacts.

## Limitations

This is a learning lab, not production payment software. Public demo credentials, local HTTP, SQLite and in-memory rate limiting are unsuitable for public deployment. The optional OpenAI adapter has mocked tests and requires a separately configured API key for live use. There is no cloud deployment, encryption at rest, distributed rate limiter, MFA, account-wide session revocation or production monitoring. Do not expose the service to the internet or use real customer data. The tests demonstrate specific properties and do not establish complete security.

## Git workflow

~~~text
git init
git status
git add .
git commit -m "Add local payment security lab and regression tests"
~~~

Use meaningful commits as you work. Review staged changes for secrets before committing. Publish only after reviewing the repository.
