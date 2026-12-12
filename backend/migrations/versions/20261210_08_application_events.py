"""Move each legacy application timeline item to the event log."""
from datetime import UTC, datetime

from alembic import op
import sqlalchemy as sa


revision = "20261210_08"
down_revision = "20261210_07"
branch_labels = None
depends_on = None
EVENTS = {"status_changed", "resume_linked", "pack_built", "pack_frozen",
          "follow_up_set", "follow_up_done", "note", "interview_round"}


def _event_time(value, created):
    try:
        moment = datetime.fromisoformat(value) if value else created
    except (ValueError, TypeError):
        moment = created
    moment = moment or datetime.now(UTC)
    return moment.astimezone(UTC) if moment.tzinfo else moment.replace(tzinfo=UTC)


def upgrade():
    events = op.create_table(
        "application_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("application_id", sa.String(), sa.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("from_status", sa.String()),
        sa.Column("to_status", sa.String()),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_application_events_application_id", "application_events", ["application_id"])
    op.create_index("ix_application_events_user_id", "application_events", ["user_id"])
    applications = sa.table("applications", sa.column("id"), sa.column("user_id"),
                            sa.column("timeline", sa.JSON()), sa.column("created_at", sa.DateTime()))
    conn = op.get_bind()
    for app in conn.execute(sa.select(applications)).mappings():
        previous = None
        batch = []
        for raw in app["timeline"] or []:
            entry = raw if isinstance(raw, dict) else {"text": str(raw)}
            recorded = entry.get("event")
            kind = recorded if recorded in EVENTS else "status_changed" if entry.get("status") else "note"
            target = entry.get("to_status", entry.get("status")) if kind in {"status_changed", "interview_round"} else None
            batch.append({"application_id": app["id"], "user_id": app["user_id"], "kind": kind,
                          "from_status": entry.get("from_status", previous) if target else None, "to_status": target,
                          "data": entry, "occurred_at": _event_time(entry.get("created_at"), app["created_at"])})
            if target:
                previous = target
        if batch:
            conn.execute(events.insert(), batch)
    op.drop_column("applications", "timeline")


def downgrade():
    op.add_column("applications", sa.Column("timeline", sa.JSON(), nullable=False, server_default="[]"))
    conn = op.get_bind()
    metadata = sa.MetaData()
    applications = sa.Table("applications", metadata, autoload_with=conn)
    events = sa.Table("application_events", metadata, autoload_with=conn)
    histories = {}
    for event in conn.execute(sa.select(events).order_by(events.c.id)).mappings():
        data = dict(event["data"])
        data.setdefault("created_at", event["occurred_at"].isoformat())
        data.setdefault("status", event["to_status"])
        if event["kind"] != "status_changed":
            data.setdefault("event", event["kind"])
        histories.setdefault(event["application_id"], []).append(data)
    for app_id, history in histories.items():
        conn.execute(applications.update().where(applications.c.id == app_id).values(timeline=history))
    with op.batch_alter_table("applications") as batch:
        batch.alter_column("timeline", existing_type=sa.JSON(), server_default=None)
    op.drop_table("application_events")
