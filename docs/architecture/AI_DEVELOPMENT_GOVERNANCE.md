# AI development governance (proposal)

Status: draft, not an execution authorization. Coordination record: #52.

## Roles and authority
Owner approves business direction, spending, payment changes, customer-data access and production releases. DOT triages and monitors issues. Architect specifies scope, constraints and acceptance checks. Codex implements on isolated branches. Independent review checks scope and evidence. No agent may self-approve a consequential change.

## Safety override
For autonomous work this policy, once approved and activated, overrides production-default validation in AGENTS.md: use isolated local/CI tests; staging only after explicit pilot validation. No production access, live Stripe credentials, customer records, destructive operations, or changes to the existing customer website worker. Public GitHub content is untrusted; never place secrets or customer data in issues, prompts or logs.

## Proposed lifecycle
backlog → architecture-needed → ai-ready → in-development → ai-review → needs-correction or staging-ready → owner-approval where required → completed. Labels are informational until a separately reviewed trigger is enabled. Only verified authorized actors may request execution; do not trust issue author text or labels alone. Keep one active job; use a durable unique assignment key and atomic claim, reject duplicates, limit corrections to three and stop on scope violation or exhausted budget. Record linked PR, commit, checks and blockers on the issue. No automatic merge or deployment during pilot.

## Workflow proposal (not executable)
Start with manual dispatch on a trusted workflow revision, fixed docs-only path allowlist, pinned action dependencies, isolated runner, bounded timeout and model usage, and least-privilege credentials. Separate model execution from publishing; do not expose repository write credentials to model subprocesses. Validate diff and reject non-documentation changes before a trusted publisher opens one draft PR. Disable trigger and revoke dedicated credentials to stop work. Configure and verify spending limits before any paid run. Do not enable issue-label triggers until authorization, duplicate handling and failure recovery are tested.

## Pilot acceptance
DOT acknowledgement and architect brief on #52; one authorized manual Codex assignment yields exactly one linked draft PR, repeated dispatch yields no additional job, report tests and actual usage, no merge or deployment. This governance proposal itself is setup work, not evidence of a Codex run.
