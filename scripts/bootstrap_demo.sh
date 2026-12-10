#!/usr/bin/env bash
# First-time setup only. Never run against the existing research database.
set -euo pipefail
cd "$(dirname "$0")/.."
PROJECT="${1:?Supply a unique Docker Compose project name starting transferops-demo-}"
PORT="${2:?Supply a free loopback PostgreSQL port, e.g. 55433}"
[[ "$PROJECT" =~ ^transferops-demo-[a-z0-9]+$ ]]
[[ "$PORT" =~ ^[0-9]+$ ]] && (( PORT >= 1024 && PORT <= 65535 && PORT != 55432 ))
test ! -e .env.stage2
test ! -e data/generated/stage1
test -z "$(docker ps -aq --filter "label=com.docker.compose.project=$PROJECT")"
test -z "$(docker volume ls -q --filter "label=com.docker.compose.project=$PROJECT")"
export COMPOSE_PROJECT_NAME="$PROJECT"
uv sync --locked
uv run --locked python - "$PORT" <<'PY'
import json, os, secrets, socket, sys
from pathlib import Path
from transferops.data_generation.generator import generate_split
from transferops.data_generation.validation import verify
root = Path.cwd()
port = int(sys.argv[1])
with socket.socket() as s:
    s.bind(('127.0.0.1', port))
config = json.loads((root / 'configs/synthetic_data.json').read_text())
for split in ('development', 'validation'):
    spec = config['splits'][split]
    dest = root / 'data/generated/stage1' / split
    generate_split(dest, split, spec['seed'], spec['transfers'], spec['pairs'])
    verify(dest, root / 'configs/transfer_eligibility.csv')
    print('[PASS] Fresh deterministic population:', split, spec['transfers'])
assert not (root / 'data/generated/stage1/locked').exists()
fd = os.open(root / '.env.stage2', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, 'w') as f:
    f.write('TRANSFEROPS_STAGE2_PASSWORD=' + secrets.token_hex(24) + '\n')
    f.write(f'TRANSFEROPS_STAGE2_PORT={port}\n')
PY
make db-up
make db-migrate
make db-load
make journal-demo
make verify-journal
uv run --locked python scripts/run_journal_demo.py --require-replay
make verify-db
make reconcile-baseline
make persist-assessments
make verify-assessments
make monitor-operations
make investigation-baseline
make api-smoke
uv run --locked python scripts/serve_demo.py --smoke
printf '\nFRESH OPERATIONAL DATABASE AND CONSOLE READY\n'
printf 'To reopen: uv run --locked python scripts/serve_demo.py\n'
printf 'To stop database: COMPOSE_PROJECT_NAME=%s make db-stop\n' "$PROJECT"
