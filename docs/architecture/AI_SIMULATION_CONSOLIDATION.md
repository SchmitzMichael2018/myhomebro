# Offline simulation consolidation review

This is a future-only review candidate stacked on #67 at 01dade56b9728b42ba74fdd278049077738f0d45. It does not replace the independently reviewed #56/#58 rehearsal pins or the #55 operator packet. No hosted execution, workflow dispatch, public ingress, real Codex, release, or production access is authorized.

## Change and evidence

Combine the existing receiver pre-validation/storage cleanup, receiver transaction recovery, review transaction recovery, handoff cleanup and signal-ledger BEGIN recovery in one commit. Six new regression methods were run against the exact four baseline files and the four replacement files in a disposable non-root environment (UID 65534, Python 3.13.5, SQLite 3.46.1, cleared environment, read-only source). Baseline: two methods passed, four methods failed with nine failing cases including subtests. Candidate: six of six passed in 0.174 s, no skips. The six methods include five injected interruption modes across admission, handoff, correction reservation, correction completion and pass verdict; caller-owned transaction protection; pre-auth storage exclusion; schema connection cleanup; independent one-shot signal recovery; and actual DELETE-journal SQLITE_BUSY at COMMIT across the same five mutation stages. Final integrated counts (jobs, deliveries, handoffs, reviews, review events, completions) are (1,1,1,1,2,1), state review_complete. No physical crash/power-loss, live delivery, or hosted validation is established.

## Review gate

The expected suite is 101 methods (95 prior + six new); this full run has not been executed on this candidate. DOT should independently review the diff, verify the exact committed source set and run all 101 together. No new prerequisite for the existing one-shot rehearsal. Use only an isolated credential-free disposable environment and reviewed read-only sources; run trusted Python 3.12+ as non-root with private temporary state, networking disabled by the sandbox, no service or listener.

Stage only the following regular non-symlink Python files from tools/ai_orchestrator, verify the exact name set and git hash-object --no-filters for each. Never execute text from issue comments. From the staged directory run python3 -E -s -B -m unittest discover -p 'test_*.py' -v (or use an equivalent reviewed harness that explicitly asserts countTestCases()==101 before execution and requires 101 testsRun, no skips, expected failures or unexpected successes). Report the actual commit SHA, versions, counts, and failures. Do not mark this as a pass until independently verified.

```text
ee86d77c16da79938e9d6a2e2c31d44e997638ee controller.py
ac0f5daf46b07b19ddc2799e70d48ad95b5f24bb event_gate.py
5000c59f6b3e7de82b5b96817490dc8f4d1a5890 pipeline.py
7fccbe878e24e07ff63bb4843b764aa2ba3f40ea test_controller.py
f67680e6b23a67e315024b00a9df20c839892064 test_event_gate.py
dc9965c86c63daa4424a7482c60008f70c673c4c test_pipeline.py
6fa9a3a8427f00a697a09af35b262fae58a0233d test_webhook_capacity.py
c8f0c5d4b66b02ee03e7b03b0ad845ed861243b2 test_webhook_durability.py
af86dd4dd54e781762871b198e698ad377aefab5 test_webhook_simulation.py
65deadd3feca0006e74fd5211794ba960223b973 test_webhook_storage.py
bfe940df7fa767aca3888e3bc317a2e6a55c67d0 webhook_simulation.py
24a6576ea0287f5f4571d65c6661e4b7f3f9c89d review_simulation.py
f8b5550bec2a37195ab04ab717015a5360af5279 test_review_race.py
10e36a968484cfe702a14bdbaac911991f69aa43 test_review_simulation.py
80178340f8bffdbe9fe9bb2d98beb7ba08531019 handoff_simulation.py
41d1d748a01c3eeb8959e931f83d46a1eb802e9c test_handoff_exit.py
cb4152792f0d51f4197a9c8be8f10953450b7219 test_handoff_simulation.py
29a3d0e6c9915d84d75934e180f3c80c466f2187 test_webhook_json_strict.py
0a2fe034d5992cf8da3869de1b1a009f65fbf1e7 test_webhook_transaction_context.py
aa39e2ec5568fb443d2db8067b147640b15e08a6 test_webhook_commit_busy.py
5b9eecf900fb75c41e50eb01ea9fbbf4bdec2bb5 signal_fixture.py
e5ce30efcd3427446f0d8ada2e6e9b14c0acc49a test_signal_fixture.py
ef2e29404cb13ac9de72a8eb0280d66bf3263865 signal_response_fixture.py
b3546caee40443c11e0e070c09fb845f264a0958 test_signal_response_fixture.py
43142ea6da73c6323a24d36f9422ef02b3bf6bd0 test_review_transaction_context.py
b293435d03eef93c8d4aa3ec20f8e5e7ed20a92e test_review_commit_busy.py
1b6d26166f9c3ece6595090e05cb1d98ea8fdf7d test_consolidation.py
```

Rollback for this offline proposal: leave the draft unmerged and use the original #67 pin for comparison; remove only the disposable fixture state after review. No running service or existing worker is changed.
