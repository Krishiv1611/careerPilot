from datetime import UTC, datetime

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from models.notification_model import Notification


def notify(db, *, user_id, kind, title, body, link, dedupe_key, now=None) -> bool:
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    statement = insert(Notification).values(
        user_id=user_id, kind=kind, title=title, body=body, link=link,
        dedupe_key=dedupe_key, created_at=now or datetime.now(UTC),
    ).on_conflict_do_nothing(index_elements=["dedupe_key"]).returning(Notification.id)
    return db.scalar(statement) is not None
