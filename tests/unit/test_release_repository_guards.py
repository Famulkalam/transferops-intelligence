"""Repository chunking and unmanaged-load controls in isolated fixtures."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from sqlalchemy import Engine, create_engine, text

from transferops.database import repository
from transferops.database.contracts import Population, Row


@pytest.mark.parametrize("size", [0, 1, 1000, 1001, 2001])
def test_insert_rows_chunk_conservation(size: int) -> None:
    engine = create_engine("sqlite:///:memory:")
    rows: list[Row] = [{"identity": f"T-{n}"} for n in range(size)]
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE fixture (identity TEXT PRIMARY KEY)"))
            repository.insert_rows(conn, "main", "fixture", rows)
            assert {r[0] for r in conn.execute(text("SELECT identity FROM fixture"))} == {
                row["identity"] for row in rows
            }
            assert conn.execute(text("SELECT count(*) FROM fixture")).scalar_one() == size
    finally:
        engine.dispose()


@pytest.mark.parametrize("case", ["partial", "different"])
def test_load_never_overwrites_unmanaged_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    def population(_root: Path, split: str) -> Population:
        return Population(split, "a" * 64, {})

    monkeypatch.setattr(repository, "read_population", population)
    engine = MagicMock(spec=Engine)
    conn = engine.begin.return_value.__enter__.return_value
    receipt = MagicMock()
    receipt.scalar_one_or_none.return_value = None if case == "partial" else "b" * 64
    count = MagicMock()
    count.scalar_one.return_value = 1
    conn.execute.side_effect = [MagicMock(), receipt, count]
    reason = "Partial or unmanaged" if case == "partial" else "no overwrite"
    with pytest.raises(ValueError, match=reason):
        repository.load(engine, tmp_path)
    assert all("INSERT" not in str(call.args[0]) for call in conn.execute.call_args_list)
    assert engine.begin.return_value.__exit__.call_args.args[0] is ValueError
