# Historical evidence replay — Stage 12C

The six research and browser-demonstration scripts were accepted locally before
being integrated into this repository. Their original executable bytes are
identified by `research/historical/scripts.sha256`. The source manifest records
all 131 files of the accepted staged Stage 9B tree. These files are archival
research records, not newly refactored, typed production modules. Their `.py.txt`
extension distinguishes the historical records from maintained Python modules.
They are still included in the text credential scanner. Two scanner comments
on the simulation's public synthetic report hashes are removed by the replay
loader, which checks the original SHA-256 before execution. No other comments
or code are transformed. The original Downloads files and receipts are retained.

`make verify-console` reconstructs the original HEAD and staged tree in a
disposable detached Git worktree. It checks the exact source file inventory,
SHA-256 of every original file, and original staged-diff fingerprint. It links
only the required accepted report folders and local database configuration;
no locked population is linked. It then runs the original console startup
checks using the locked interpreter. The current checkout and index remain
unchanged. It requires the full local Git history and pre-existing reports and
database, and is not a clean-clone bootstrap. A shallow checkout may not have
the historical commits. No Git history is fetched by the launcher.

`make console` serves the same historical evidence and live PostgreSQL review
history on loopback port 8766, read-only by default. For an explicitly enabled
synthetic validation review demo, run `make console-review-demo`. The application
is not a public service and must not be exposed to untrusted networks. Financial
assessment records stay frozen. A write-enabled review changes review history;
it does not clear a financial discrepancy. The launcher is a historical replay
bridge, not a claim that later code changes have been evaluated by old receipts.

## Accepted scoped results

- 8,000 assessed development/validation transfers, 26,657 instructions and
  103,494 canonical evidence events. The 2,000-transfer reserved split has not
  been evaluated by the operational engine.
- 8,025 investigation packets; 3,160 critical baseline discrepancies detected.
- 263 tests passed at Stage 9B, including 18 live database tests.
- 720 separately constructed financial challenges and 48,150 invalid advisory
  proposal probes passed (six probes per investigation, not independent attacks).
- 32 real inference responses on 16 development cases. The revised model
  recommended escalation in every case, with zero preferred-action agreement.
  Deterministic recommendations remain the default.
- 450 simulation replications; improvements conditional on hypothetical handling
  times, not measured business savings. No statutory deadline inference.
- Browser review readback accepted: two persisted synthetic analyst actions,
  unchanged financial evidence, no new closure authority.

## Remaining release work

The original acceptance register is a plan, not proof of execution. A separate
traceability assessment is required before changing any gate. The scoped
challenge harness partially touches 17 of 101 scenario families. Critical branch
coverage, independent reserved-population evaluation, general settlement intake,
full deadline clock histories, authoritative corporate-action adjustments,
durable workflow attempts and unattended schedules remain open. The public demo
must be separately designed for safe read-only access. The archival replay does
not establish a clean bootstrap or production security. The Starlette/HTTPX
warning is still open. No actual brokerage data or affiliation is implied.
