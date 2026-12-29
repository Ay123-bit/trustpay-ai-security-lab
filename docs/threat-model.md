# Threat model

## Scope and assets

The local API handles synthetic support cases, transaction records, sessions, refund requests and audit events. Assets include account identity, private case fields, transaction integrity and service availability. Actors include support staff, reviewers and an untrusted caller. Case text and proposed AI tool calls cross trust boundaries.

## STRIDE review

| Threat | Example | Control | Verification |
|---|---|---|---|
| Spoofing | Invalid login or stolen session | Password hashing, expiring tokens | Authentication tests |
| Tampering | Support user tries to approve a refund | Reviewer role and pending-state check | Refund test |
| Repudiation | Actor disputes approval | Structured audit event | Audit test |
| Information disclosure | User reads another user's case | Resource ownership and field minimization | Ownership and AI tests |
| Denial of service | Repeated login or oversized body | Local rate and size limits | Limit tests |
| Elevation of privilege | AI proposes an approval tool | Tool allowlist and server-side checks | Tool policy test |

## Risk prioritization

Cross-user disclosure and unauthorized approval have high potential impact. Resource checks and separate approval reduce these risks. Session theft remains a concern because the lab lacks TLS and revocation. The local limiter does not protect multiple server instances. Review these limitations before any deployment.

## OWASP mapping

Broken access control maps to ownership checks. Authentication failures map to login and session controls. Injection risks map to parameterized SQL. Security logging failures map to audit events. Insecure design maps to the separate approval workflow. This is a selective mapping, not a complete OWASP assessment.

## Review record

For each finding record the affected endpoint, observed behavior, impact, evidence, fix, retest and remaining risk. Record only findings you actually reproduce.

## Optional external AI boundary

When explicitly enabled, the OpenAI adapter sends the synthetic category and message to the Responses API. The private database field is excluded. Free text can still contain sensitive information, so this is not a general-purpose redaction control. The adapter requests structured output, validates it locally and rejects errors or refusals. It exposes no model tools. A malicious message can still influence summary wording. Review summaries before relying on them.

The optional Gemini adapter sends the same minimized synthetic fields to Google's generateContent endpoint. It requests JSON output, validates the result locally and rejects incomplete or blocked responses. No tools are exposed.

The API key is read from the environment. Redirects are rejected and provider error details are not returned to clients. Live provider retention and billing depend on the API account configuration.

AI summaries have a per-user request limit and a process-local concurrency bound. These controls reduce accidental bursts. They do not enforce a shared spending budget across processes. Production would require distributed quotas, provider budget controls and monitoring.
