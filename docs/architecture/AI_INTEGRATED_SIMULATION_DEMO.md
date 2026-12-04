# Offline integrated simulation: reproducible demonstration

This is a local fixture only, not a deployment or authorization to invoke Codex. It must not use an existing worker or ledger, real secrets, a listener, a hosted machine, or external execution.

## Evidence checklist

1. In an isolated checkout of the reviewed draft PR #58, record the full `git rev-parse HEAD` SHA, clean worktree status, Python version and SQLite version. Confirm the reviewed parent is `458807d2bf466ac488a432f80edc94c03db061b0`; record the actual tested descendant SHA, not the parent as a substitute. Verify the source/test blobs against that commit. Review the code before running it.
2. With no credentials or network needed, run `python3 -m unittest discover -s tools/ai_orchestrator -p test_handoff_exit.py -v` and then `python3 -m unittest discover -s tools/ai_orchestrator -p 'test_*.py' -v`. Record commands, exit status and actual counts. Expected 3 focused tests and 57 combined tests; an expected count is not a test result. Each focused test creates its own disposable temporary database.
3. The focused fixture forcibly exits a child interpreter immediately before or after the actual SQLite commit, without Python cleanup. Before commit, both handoff rows must be absent and retry must create them once; after commit, both must remain and replay must not recreate either. The third test interrupts the boundary between schema initializers; opening the resulting empty ledger must not admit an assignment and handoff must reject it. The test then admits a signed synthetic event, completes a synthetic correction and review, reopens, and prints final counts.
4. Record the printed counts in this order: receiver jobs 1; delivery receipts 1; handoff markers 1; review assignments 1; verdict receipts 2; correction completions 1. Final state must be `review_complete`; synthetic usage is zero and draft PR is null. No result is release authorization. Capture only fixture evidence, no tokens or customer data.

## Boundaries

The local child exit tests use explicit exit codes and a bounded timeout; they are not tests of interruption inside SQLite COMMIT, power failure, filesystem corruption, host recovery, or network delivery. Schema reopening is demonstrated only for a new disposable fixture interrupted between the two initializers, not arbitrary malformed schemas, production migration, or concurrent migrations. Replay validates pinned mapping and snapshot shape, not full review-event history integrity or tamper-proof storage. No real authentication, dispatch, PR publication by the fixture, or deployment is provided. Hosted rehearsal (#55) requires separate owner approval; do not run this checklist on the host without it.
