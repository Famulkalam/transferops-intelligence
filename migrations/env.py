"""Alembic execution for the explicit, versioned PostgreSQL schema."""

from pathlib import Path

from alembic import context

from transferops.database.settings import make_engine

ROOT = Path(__file__).resolve().parents[1]

if context.is_offline_mode():
    context.configure(dialect_name="postgresql", literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = make_engine(ROOT)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
