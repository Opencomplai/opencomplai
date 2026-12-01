# Webhooks

Webhooks are not implemented in this release. Nothing in the gateway or the CLI posts to a URL you give it.

What to use instead:

- **Gate on the result.** `opencomplai check` exits `0`, `1`, `2`, `3` or `4` (see [Exit codes](../cli/exit-codes.md)) and writes `compliance-artifact.json`. A CI job can act on either, for example by posting a message when the step fails.
- **Write reports other tools read.** `opencomplai check` can also write a JUnit report, SARIF and a Markdown summary (see [`check`](../cli/check.md)).
- **Append your own events.** `POST /v1/evidence/events` adds an event to the evidence ledger, and `GET /v1/evidence/verify-chain` tells you whether the chain is intact. The gateway has no endpoint that lists or streams events, so the ledger is a record to verify, not a feed to consume.
