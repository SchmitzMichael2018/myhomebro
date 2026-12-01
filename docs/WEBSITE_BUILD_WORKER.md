# Hosted website build worker

The staging worker runs on a Linux host independently of the operator's PC. Use
a private volume outside the checkout and a dedicated worker account. Install
Python 3.10+, the Codex CLI, and a supported Linux sandbox. Use a staging
OpenAI project key scoped to inference and inject it as `CODEX_API_KEY` from
the host's secret store. Never put the key in the queue, repo, or Django
configuration. Use fictional staging requests for the initial smoke test.

On the host, start this command under its process supervisor and configure it
to restart on failure. On PythonAnywhere, use an Always-on task only after
verifying a sandboxed Codex build can write to its own workspace on that host.

```sh
python3 /path/to/myhomebro/scripts/website_build_worker.py --queue /private/staging-website-jobs serve
```

For the smoke test, export the fictional project's brief with staging's
`prepare_website_build` command and copy it to the worker host along with a
staff-approved static baseline. Submit from the worker host:

```sh
python3 /path/to/myhomebro/scripts/website_build_worker.py --queue /private/staging-website-jobs enqueue /private/brief.json /private/baseline
```

The queue prints a job ID. The worker logs only status at the queue level,
while Codex's build output may include brief contents. Keep worker logs
private. The job contains one status marker and a separate writable
`work/` directory. A successful job has `ready`, `work/site/index.html`,
and `work/review/qa.md`. A stopped worker's running job becomes
`interrupted` on restart. Inspect failures and submit a new job if appropriate.
The worker leaves all drafts private and is independent of project status,
notifications, publishing, and payments.

This worker's producer is currently the staging command-line smoke test.
A subsequent staff action can enqueue builds through an authenticated
integration once the host and private draft delivery path are verified.
