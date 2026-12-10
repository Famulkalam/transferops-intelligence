# Stage 8A: external n8n runtime pilot

This increment proves a real Docker-hosted n8n CLI can import and execute workflow
JSON against the live loopback Uvicorn API. No brokerage data, external calls,
real transactions, financial writes or locked evaluation records are used.

| Workflow | Implemented scope |
| --- | --- |
| WF-03 | Deadline clock evidence coverage (not actual SLA breach scheduling) |
| WF-04 | All 431 candidate alerts, through fixed snapshot pagination |
| WF-07 | Both management overviews and a critical queue sample per split |

These are manual-trigger snapshot workflows, not yet recurring scheduled jobs.
Their HTTP responses must match direct requests to the same verified API.
Each executes twice; a deliberately incorrect token must produce HTTP 401,
then a manual execution with valid authentication must reproduce the first result.
No financial posting or review write is performed. No workflow is published.

## Runtime boundary

Docker Desktop, n8n 3.5.6, existing locked Python and PostgreSQL. The image ID
is recorded in the local receipt. An ephemeral n8n container is created without
published ports, with only workflow JSON copied into the disposable container (no host repository
mount). The API is
bound to 127.0.0.1; the container uses host.docker.internal. A connectivity
probe fails closed rather than exposing the API on other interfaces. Only a
short-lived random token is passed to the isolated container; no credentials
are committed. Environment access is enabled only in this trusted, disposable
CLI runtime. Do not reuse that setting for a shared or public n8n deployment.

The runner stores verified response fingerprints and runtime identity at
`data/generated/stage8a/runtime_receipt.json`. It does not store the token or raw
execution payloads. This is evidence of external execution, not a durable n8n
execution database. The isolated n8n database is discarded with its container.

## Outstanding scope

WF-01 reconciliation scheduling, WF-02 event intake, WF-05 evidence-grounded AI,
WF-06 authorised review, WF-08 automatic retry and durable execution history,
real schedule/webhook triggers, full milestone history and persistent alerts
remain open. The authentication failure and manual retry are not WF-08 acceptance.
No external financial service is connected. Future work should introduce
transactional workflow receipts and distinguish logical runs from attempts.

## References

- https://docs.n8n.io/hosting/cli-commands/
- https://docs.n8n.io/hosting/installation/docker/
- https://docs.n8n.io/hosting/configuration/environment-variables/security/
- https://docs.docker.com/desktop/features/networking/networking-how-tos/
