"""Human review of real persisted synthetic investigation items, not financial clearance."""

from sqlalchemy import Connection, text

from transferops.operations.persistence import schema_for


def record_review(
    conn: Connection,
    split: str,
    run_id: str,
    item_id: str,
    command_id: str,
    actor: str,
    action: str,
    note: str,
) -> bool:
    schema = schema_for(split)
    if action not in {"ACKNOWLEDGE", "ESCALATE"}:
        raise ValueError("Unsupported review action; financial closure is not a review action")
    if any(not s.strip() or len(s) > 1000 for s in (command_id, actor, note)):
        raise ValueError("Invalid review evidence")
    params = {
        "run": run_id,
        "item": item_id,
        "command": command_id,
        "actor": actor,
        "action": action,
        "note": note,
    }
    # Lock the existing queue item, so all review commands for this item serialize.
    conn.execute(
        text(
            f"SELECT item_id FROM {schema}.investigation_items "
            "WHERE run_id=:run AND item_id=:item FOR UPDATE"
        ),
        params,
    ).one()
    previous = conn.execute(
        text(
            f"SELECT actor,action,note FROM {schema}.investigation_reviews "
            "WHERE run_id=:run AND item_id=:item AND command_id=:command"
        ),
        params,
    ).one_or_none()
    if previous is not None:
        if tuple(previous) != (actor, action, note):
            raise ValueError("Conflicting review replay")
        return False
    last = conn.execute(
        text(
            f"SELECT sequence,action FROM {schema}.investigation_reviews "
            "WHERE run_id=:run AND item_id=:item ORDER BY sequence DESC LIMIT 1"
        ),
        params,
    ).one_or_none()
    if last is not None and (last[1] == "ESCALATE" or action == "ACKNOWLEDGE"):
        raise ValueError("Review action does not progress the investigation")
    sequence = 1 if last is None else int(last[0]) + 1
    conn.execute(
        text(f"""INSERT INTO {schema}.investigation_reviews
        (run_id,item_id,sequence,command_id,actor,action,note)
        VALUES (:run,:item,:sequence,:command,:actor,:action,:note)"""),
        {**params, "sequence": sequence},
    )
    return True
