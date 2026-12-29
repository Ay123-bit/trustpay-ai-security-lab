# Internship skills and practice

Use this checklist to prepare for the role. Practice items are suggested learning activities. Completion of a project does not establish a certification, club membership or cloud experience.

| Skill | Project evidence or practice |
|---|---|
| Confidentiality | Explain why Alice cannot read Bob's case. Run the ownership test. |
| Integrity | Explain why approval requires a separate reviewer and a pending request. |
| Availability | Explain the request body and login limits, and their local-only limitations. |
| Authentication and authorization | Trace login, bearer session lookup and resource checks in app/main.py. |
| Least privilege | Explain the AI tool allowlist and reviewer role. |
| OWASP web risks | Map broken access control, injection, authentication failures, insecure design and logging failures to docs/threat-model.md. Review remaining OWASP categories separately. |
| Encryption basics | Explain hashing versus encryption, TLS in transit and encryption at rest. This lab hashes passwords and tokens. It does not implement TLS or disk encryption. |
| Threat modeling | Review the STRIDE table, identify trust boundaries and propose one mitigation with a test. |
| Python | Trace a FastAPI route, Pydantic validation and a SQLite query. Add a test for an edge case. |
| Git and CLI | Create a branch, inspect git diff, commit a tested change and review git log. |
| Networking and HTTP | Explain loopback, ports, DNS, TCP, TLS, JSON, HTTP methods and 401, 403, 404, 422 and 429 responses. |
| Operating systems and Linux | Run the lab in a Linux environment. Inspect processes, permissions and listening sockets using ps, ls -l and ss -ltn where available. |
| APIs and web apps | Use the local /docs page to inspect requests and responses. Explain client, server, database and trust boundaries. |
| Code and log review | Inspect structured audit events in the local SQLite audit table. Explain why credentials should never appear in logs. |
| LLM basics | Explain tokens, context windows, probabilistic outputs, hallucinations and why model output is untrusted. The default adapter is a mock, with optional OpenAI integration. |
| AI security | Run the untrusted-content and tool-policy tests. Explain prompt injection, data leakage and tool misuse. |
| AI-assisted engineering | Use an assistant with synthetic inputs to propose a test. Review the diff, run tests and record corrections in the AI engineering log. |
| Communication | Write a short risk report and a weekly update using docs/communication.md. Ask a product owner about access requirements. |
| Ownership and collaboration | Track a real issue, communicate a blocker early, record a fix and retest. Ask for peer review. |
| Ethics and confidentiality | Test only your own local lab or explicitly authorized training environments. Keep real customer data out of prompts and repositories. |
| Cloud | Study identity, network boundaries, secret management and logging on a cloud platform. Sketch a deployment with private storage and least-privilege identities. No cloud deployment is included. |
| Security tools | Inspect your own local HTTP traffic with a proxy or Wireshark if available. Learn tool basics in an authorized training lab and document observations. |
| CTF and training | Participate in an authorized beginner CTF, security club or training course if available. Record actual participation and learning. Certifications require separate study and assessment. |

## Six-week learning plan

1. Foundations. Run the API, study CIA, authentication, HTTP and STRIDE. Draw the data flow.
2. Access control. Trace login and ownership checks. Run and extend authorization tests.
3. AI safety. Review context minimization, mock limitations and untrusted input tests.
4. Tool permissions. Trace the refund review workflow and explain approval separation.
5. Assessment. Review code and logs, document a reproduced issue if found, fix it and retest. Review a local request in a permitted tool.
6. Communication. Prepare a five-minute demo, a risk summary and a short account of your actual AI-assisted work.

## Interview prompts

- Why can an authenticated user still be denied a resource?
- What would change if case text contained a malicious instruction?
- Why does the mock adapter provide limited evidence about a real LLM?
- How would you protect a production session and manage secrets?
- Which finding would you prioritize and what would you tell the product manager?
