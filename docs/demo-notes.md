# Five-minute interview demo

1. Describe the fictional support workflow and the assets worth protecting.
2. Start the API and run scripts/demo.py. Show the denied cross-user request.
3. Trace the server-side ownership check and explain the 404 response.
4. Show the mock AI summary and the rejected tool request. Explain why a real model needs the same independent permission checks.
5. Show the pending refund and separate reviewer approval. No payment is executed.
6. Run pytest and discuss one remaining risk, such as missing TLS in this local lab.

## Verification record

The included implementation was tested locally with Python 3.12. The security suite passed 8 tests. A live loopback demo returned 200 for an owned transaction, 404 for another user's transaction, 403 for an unknown tool and 403 for support approval. Reviewer approval changed the synthetic request status without executing a payment.

The test run reported a pytest plugin deprecation warning. Re-run the suite in your own environment and record the results before presenting them.

## Questions to discuss

- Does the reviewer need access to every case, or should access be scoped by team?
- How would you revoke a stolen session?
- What controls would you add before sending any text to a real model?
- How would you measure availability and monitor repeated denied requests?
