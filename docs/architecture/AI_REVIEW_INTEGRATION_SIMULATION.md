# Offline review integration rehearsal (proposed)

Scope: #52, #56, #57; #55's separate hosted rehearsal remains owner-gated. No network, worker, publishing, credentials, spend, deployment, or public listener. This is an acceptance plan, not integrated execution evidence.

## Receipt semantics

`outcome` is immutable receipt history. `replay` marks a duplicate; `current` is a transaction-boundary snapshot, not a lease or authorization and can be stale by the time the caller receives it. `new_reservation` is populated only on initial reservation. Even a first receipt can race cancellation; a future consumer must atomically validate current assignment, revision, reservation and state and durably claim the work before acting. Do not dispatch from a historical receipt or from a snapshot; the claim mechanism is not implemented. Terminal cancellation cannot undo an external action and no external actions exist in this fixture.

Cancellation and completion serialize under SQLite BEGIN IMMEDIATE. If cancellation wins, reject the late completion without a receipt; if completion wins, record the replacement revision once and then cancel it. In both cases, reopened state remains cancelled and historical replay cannot reserve or reopen work.

## Proposed no-network end-to-end fixture

- Pin #56 at 0176f4ad51b2e24606b16d4bc3c99d092f114956 and the reviewed #57 candidate SHA; use empty disposable SQLite state and a literal synthetic HMAC key. Run only standard-library unittest in an isolated environment. Keep the existing workers and their data untouched.
- Submit an in-process signed labeled issue-52 fixture using the fixed receiver repo/sender/label/assignment and base/spec digest. Reject disabled, unsigned, wrong-scope and conflicting input. A valid delivery creates one queued receiver assignment; matching replay and a second delivery for the same assignment do not create another.
- Invoke only the deterministic receiver process function. Verify its zero-usage, null-PR simulation result. The receiver's assignment ID differs from the standalone review fixture ID; never assume they are interchangeable. Specify an explicit fixed mapping and deterministic fixture revision bound to the receiver base/spec/result before bridging. Do not take revisions, instructions or verdicts from event content.
- Design a durable idempotent handoff before implementing the bridge: store the mapping and review initialization atomically with the handoff marker, ideally in one isolated SQLite transaction with a unique receiver-assignment key. Existing functions own their transactions; calling them sequentially across two ledgers is not atomic. Design transaction ownership or a recoverable outbox explicitly, with restart tests at the boundary. Reject inconsistent mappings and avoid resetting an advanced review to the initial revision.
- Drive one synthetic correction from the fixed initial fixture revision, record a distinct fixed replacement revision, replay the same correction completion after reopening, then record a synthetic passing review. Assert one receiver job, one handoff, one review assignment, one correction reservation, one completion, one terminal review result, zero usage and no PR publication. Duplicate receipt or handoff after completion must not change the result.
- Independently exercise interruption before/after handoff commit, concurrent duplicate handoff, cancellation racing completion, stale/conflicting receipts and a capacity or storage failure. No side effects on rejection; restart must converge to one result. A terminal pass is review-only, never permission to merge, deploy or execute.

A future isolated draft should implement and test the fixed mapping and transaction boundary only after review of this plan. Do not modify the pinned #56 branch. No hosted or genuine GitHub-delivery evidence is claimed.
