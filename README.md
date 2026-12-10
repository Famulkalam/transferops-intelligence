# TransferOps Intelligence

**Securities transfer reconciliation, operational resilience and capacity intelligence.**

[Interactive demonstration](https://famulkalam.github.io/transferops-intelligence/) · [Executive case study (PDF)](docs/transferops-case-study.pdf) · [Run locally](#run-the-local-workbench) · [Evidence and limitations](docs/release_evidence.md)

Independent synthetic financial operations project by **Famul Kalam**. The public demo is read-only; the local workbench connects to PostgreSQL through an authenticated API. No real customer data or assets, no affiliation with any brokerage.

![Actual read-only portfolio interface showing reserved financial evaluation and project scale](docs/assets/portfolio-overview.png)

## Results at a glance

| Financial control | Observed result |
|---|---:|
| Synthetic transfers assessed | 10,000 |
| Financial instructions | 33,336 |
| Canonical financial events | 129,472 |
| Repeated evidence deliveries identified | 1,402 |
| Applicable critical discrepancies, reserved split | 787 / 787 |
| Incorrect financial matches, reserved split | 0 |
| Automated tests in fresh isolated database trial | 323 passed |
| Expanded capacity simulation | 2,160 runs / 72 configurations |

The 8,000-transfer development/validation population is operational; the separate 2,000-transfer reserved population was evaluated offline. The explicit-reference financial baseline uses synthetic labels from the same generator; results are not real-world accuracy estimates. Coverage of the frozen package was 94.94% combined and 91.84% branch, with all 12 selected modules at or above 90% branch coverage. These measures predate the final HTML and server launcher.

## 1. Financial investigation: external confirmation is not enough

A counterparty may confirm a transfer even when the internal custody posting is missing. The engine compares the expected instruction, external settlement evidence and internal movement, using exact Decimal arithmetic and evidence identities. An analyst can acknowledge or escalate a discrepancy without clearing the financial obligation.

![Verified 298-share investigation and historical review timeline](docs/assets/investigation.png)

The selected synthetic case had 298 expected shares, 298 externally confirmed and zero internally posted. Two analyst actions were persisted and independently checked; the financial residual remained 298 shares and closure remained blocked.

## 2. Operational resilience

A scoped n8n settlement-intake pilot deliberately failed **after** committing a synthetic transaction. Automatic retry identified the already-recorded commands without inserting duplicates. Separate journal demonstrations cover cash completion, ambiguous evidence and a reversal that reopens a securities case. Five workflow IDs have actual scoped runtime evidence; unattended scheduling and general intake are not complete.

## 3. Capacity intelligence: throughput is not the only objective

At 120 investigations/day with four analysts, a hypothetical 20% reduction in initial handling time reduced simulated end backlog from 571.5 to 75.6 (86.8%), with approximately 496 additional completed investigations over 30 working days. Staffing cost was fixed; this is not realised savings.

The expanded experiment compares three demand levels, four staffing levels and six policies. Aggressive priority ageing can reduce backlog while harming critical service: at 180 arrivals/day and four analysts, critical target misses rose from 0.06% to 82.50% under the tested ageing policy.

![Actual capacity decision lab with policy and staffing controls](docs/assets/capacity-lab.png)

All staffing costs, time reductions and service targets are assumptions. The selection minimises staffing cost among tested feasible configurations, not total cost or globally optimal staffing.

## Architecture

```mermaid
flowchart LR
    A[Synthetic operational evidence] --> B[Identity and precision controls]
    B --> C[PostgreSQL canonical evidence]
    C --> D[Deterministic reconciliation]
    D --> E[Versioned assessments and investigations]
    E --> F[Authenticated FastAPI]
    F --> G[Local analyst workbench]
    G -->|Review only| H[Persistent review history]
    H --> F
    I[Scoped n8n pilots] --> F
    E --> J[Offline simulation and evaluation]
    J --> K[Curated read-only public demo]
```

Python · PostgreSQL · SQLAlchemy · Alembic · FastAPI · n8n · Docker Compose · HTML/CSS/JavaScript · discrete-event simulation. Ruff, mypy, pytest, Hypothesis and uv support reproducible engineering. The experimental local LLM was not promoted; deterministic recommendations remain the default.

## Run the local workbench

Requirements: Git, uv, Python 3.12.16 (managed by uv), make, Docker Engine with Compose (Docker Desktop on macOS). From a **fresh checkout** with no `.env.stage2` or generated data, choose a unique unused Compose project and free loopback port other than 55432:

```bash
bash scripts/bootstrap_demo.sh transferops-demo-local 55433
uv run --locked python scripts/serve_demo.py
```

Open <http://127.0.0.1:8766/>. The workbench is read-only by default. To demonstrate synthetic validation-only review actions, stop the server and launch:

```bash
uv run --locked python scripts/serve_demo.py --allow-reviews
```

Never expose the local server to the internet. Stop it with Ctrl+C. Stop the database (preserving its volume) using:

```bash
COMPOSE_PROJECT_NAME=transferops-demo-local make db-stop
```

The bootstrap regenerates only development and validation populations, creates the journal fixtures, applies migrations, imports evidence, persists assessments and runs API smoke checks. It does not require historical Git worktrees, Ollama, n8n runtime receipts or reserved data. The historical research replay path is retained for provenance and requires the original research checkout, historical Git commits and locally retained receipts; it is not the public launch path.

### Reproduce engineering checks

After bootstrap, with the database running:

```bash
make lint format-check typecheck
TRANSFEROPS_LIVE_DB=1 uv run --locked pytest --cov=transferops --cov-report=term-missing
make verify-db verify-assessments
```

`make check` provides the standard engineering checks. Live PostgreSQL tests are opt-in. The 323-test fresh-source trial was executed on macOS/ARM64; hosted CI and other environments must be verified separately.

## Evidence and scope

| Area | Evidence |
|---|---|
| Release results and limitations | [Evidence index](docs/release_evidence.md) · [Metrics JSON](docs/release_metrics.json) |
| Financial rules | [Business rules](docs/business_rules.md) · [Domain model](docs/domain_model.md) |
| Database and architecture | [Architecture](docs/architecture.md) · [Data dictionary](docs/data_dictionary.md) |
| Operational scope | [Release scope](docs/release_scope.md) |
| Research records | [Historical replay](docs/research_replay.md) · `research/stage13c-source.zip` |
| Implementation | `src/transferops/`, `automation/`, `migrations/`, `configs/`, `tests/` |

The financial baseline does not authorise full-population closure because administrative histories are missing. All 8,000 operational transfers lack evidenced starting clocks; 17 separate deadline scenarios demonstrate supported rules. Corporate-action candidates are not confirmed entitlements. General intake, complete scheduling, durable workflow-attempt history and production-grade access management remain outside the released scope. The original production-style acceptance register is not fully certified.

**Author:** Famul Kalam · [LinkedIn](https://www.linkedin.com/in/famulkalam/)
