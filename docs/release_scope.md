# Release scope and evidence — synthetic portfolio candidate

This independent demonstration is not affiliated with any financial institution and is not a production brokerage system. It processes no real customer data or assets.

## Financial authority

The explicit-reference baseline was assessed on 8,000 development/validation transfers and 2,000 reserved synthetic transfers. The reserved evaluation (6,679 instructions) detected 787/787 applicable critical discrepancies, with zero incorrect financial matches, residual errors or outcome errors. Predictions were fingerprinted before label access. The generator is shared across splits; this is not independent real-world validation. Advanced matching and reversal capabilities are separately scoped pilots. Financial clearance is blocked in the full-population baseline because administrative histories are missing.

## Operational and analytical scope

- The local database includes 8,000 operational transfers and 8,025 investigation items. The fresh launch regenerates development/validation only; it neither imports nor reevaluates the reserved population.
- Local authenticated console supports inspection and optional validation-only acknowledgement/escalation. It does not post assets or clear financial discrepancies. Local synthetic principal only, not production RBAC.
- Five n8n workflow IDs have actual scoped runtime receipts. General counterparty intake, unattended scheduling, and a durable attempt registry remain incomplete. The public workflow visual is a historical explanation, not a live execution.
- 431 corporate-action alert candidates are not confirmed entitlements or adjustments. All 8,000 portfolio deadline clocks lack starting evidence; the 17 clock scenarios are separate demonstrations, not inferred deadlines.
- 2,160 simulation runs compare 72 configurations. Handling-time reductions, staffing cost and service constraints are hypothetical, not measured broker performance. Confidence intervals are marginal intervals of replication means, not joint guarantees. The cost ranking excludes automation capital and operating costs.
- The experimental LLM was not promoted; deterministic advice remains the default.
- 323 accepted tests, 94.94% combined coverage and 91.84% branch coverage are the frozen Stage 13B.2 evidence. All 12 selected modules reach 90% branch coverage. The full original 20-gate register is not certified: the pre-holdout assessment recorded 18 partial and 2 open gates; 32/34 critical families had partial evidence, 2 had no mapped direct evidence (SCN-035, SCN-064). Reserved baseline acceptance improves the scoped financial evidence, not all gates.

## Run locally from a fresh checkout

Requirements: uv, the locked Python toolchain, Docker Compose, Git, make. From the repository root, choose a unique unused Compose project and port other than the research port 55432:

```sh
bash scripts/bootstrap_demo.sh transferops-demo-local 55433
uv run --locked python scripts/serve_demo.py
```

Open http://127.0.0.1:8766/. For synthetic validation-only reviews, stop the console and run `uv run --locked python scripts/serve_demo.py --allow-reviews`. Do not expose this server to the internet. Stop the database with `COMPOSE_PROJECT_NAME=transferops-demo-local make db-stop`. Existing research operators should use their existing database, not bootstrap again. The historical `make console` path remains separate.

The self-contained public demo is `demo/index.html`; open it in a browser or publish that file alone on a static host. It has no live endpoints or write access. Original research receipts are retained locally, and the public presentation uses curated synthetic aggregates and the accepted 298-share example.
