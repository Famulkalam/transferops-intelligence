# Stage 7 — Local operations API increment

The API is an application boundary over the accepted synthetic PostgreSQL assessment runs. Startup
recomputes monitoring reports, checks their accepted fingerprints and fixes the run identities for
both populations. Restart after regenerating or selecting another assessment run. The health endpoint
reports startup readiness, not continuous database health. No locked data or labels are served.

## Local operation

`make api-smoke` executes authenticated in-process HTTP requests against the live database.
`make api-serve` serves on 127.0.0.1:8765, using a token from TRANSFEROPS_API_TOKEN (32 or more
ASCII characters). The token is not stored in Git or printed by the application. All data endpoints
require the X-TransferOps-Token header. The service is a synthetic single-principal local prototype,
not production authentication, RBAC, TLS, or a public-facing service. Keep it on loopback.

| Method | Path | Behaviour |
|---|---|---|
| GET | /health | Startup readiness |
| GET | /v1/{split}/overview | Explicit run identity and monitoring totals |
| GET | /v1/{split}/investigations | Ranked queue, severity filter, offset/limit |
| GET | /v1/{split}/alerts | Paginated corporate-action candidates |
| GET | /v1/{split}/transfers/{transfer_id} | Exact residuals, evidence, review history |
| POST | /v1/{split}/investigations/{item_id}/reviews | Acknowledge or escalate only |

Only development and validation are supported. Amounts are returned as exact JSON strings. The
queue and alert snapshot is fixed at startup; review history is read from PostgreSQL on detail
requests. Queue membership/severity is unchanged by acknowledgement or escalation. Review requests
must specify run_id, command_id, action, note. The actor is derived from the local service principal,
not the request. Identical review commands are idempotent; conflicts and stale runs are rejected.
The service never performs financial closure, posts funds or changes original evidence. The write
endpoint is tested with an isolated service and existing rollback-protected database review tests;
new live API tests check read endpoints and stale-run rejection, not a committed review write.

## Remaining gates

Actual n8n executions, workflow attempt records, shared operational service deployment, full-scale
advanced intake, complete deadline-clock histories, and production-grade authorisation remain open.
No claim of automation impact or real-world regulatory compliance is made. This stage adds FastAPI,
Uvicorn and HTTPX (test/dev), resolved by uv in a disposable repository before installation.
