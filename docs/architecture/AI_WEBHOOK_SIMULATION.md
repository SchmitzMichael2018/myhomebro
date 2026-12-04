# GitHub simulation ingress: review candidate

Related to #52 and #54. No deployment authorization. Based on #54 at b2de96c096d8e3c6a1ffd44629aa27243466ca7f. Existing simulator and customer website worker stay unchanged.

The new WSGI callable has no listener or executable server entrypoint. It uses a separate SQLite database, a single pinned zero-spend simulated assignment MHB-WEBHOOK-SIM-001, and a proposed dedicated label ai-simulation-only. The label has not been created or applied. Numeric sender ID is account identity, not independent human approval. GitHub event and delivery headers are not covered by the body HMAC; assignment uniqueness is independent of delivery ID. No arbitrary instructions are interpreted. Never connect this implementation to real execution.

## Offline verification
From the repository root: python3 -m unittest discover -s tools/ai_orchestrator -p test_webhook_simulation.py -v
Also run the full offline suite before hosted validation.
New tests cover signed fixtures, disabled default, scope, ping, malformed input, duplicate and changed delivery, separate SQLite reopen, changed pin, rollback before commit with retry, and WSGI body bounds. A synthetic rollback and re-open are not evidence of an actual process crash or genuine webhook.

## Before any hosted setup (separate review and authorization)
- Review code and run the complete suite at the exact head. Verify GitHub ping payload and header compatibility; create dedicated label only when approved for the test. Inspect genuine delivery metadata without retaining payload or credentials.
- Design separate least-privilege ingress and simulation processor using a fresh, private persistent ledger on the restricted staging host. Do not point it at the old service database/socket. Define account ownership, backup and recovery, filesystem permissions, schema validation, bounded ledger growth and rate limits.
- Require a reviewed HTTPS endpoint with TLS, a trusted proxy, strict framing, bounded request time and rate/concurrency, and sanitized logs. Store secret outside repository, use approved provisioning, and keep admission disabled by default. No public listener, service unit, credentials or proxy supplied by this PR.
- Test actual crash before/after commit and lost response, concurrent requests, restart, and failed-delivery reconciliation. GitHub failed deliveries require redelivery; do not assume automatic retry. Confirm one genuine label delivery and exactly one result, then repeat after restart and manual redelivery. No Codex job, model call or publishing.
- Rollback: disable admission first; stop only the new isolated ingress and processor; preserve the ledger for investigation; disable the GitHub webhook if registered. Do not touch existing simulator/customer worker. Verify ingress unreachable and no queued execution.
