"""Print weekly active appliers and follow-up completion from the application event log (read-only)."""
import argparse
from datetime import UTC, date, datetime, timedelta
import json

from models.database import SessionLocal
from services.loop_metrics_service import loop_metrics
from services.weekly_review_service import monday


def _weeks(value):
    weeks = int(value)
    if not 1 <= weeks <= 52:
        raise argparse.ArgumentTypeError("choose between 1 and 52 weeks")
    return weeks


def _line(row):
    follow_ups = row["follow_ups"]
    if follow_ups["due"] == 0:
        summary = "follow-ups none due"
    else:
        summary = f"follow-ups {follow_ups['completed']}/{follow_ups['due']} completed"
        if follow_ups["rate"] is not None:
            low, high = follow_ups["ci"]
            summary += f" ({follow_ups['rate']:.0%}, 95% CI {low:.0%}–{high:.0%})"
    return f"Week of {row['week']}: {row['weekly_active_appliers']} active appliers · {summary}"


def main(argv=None, *, session_factory=SessionLocal, today=None):
    parser = argparse.ArgumentParser(prog="python -m scripts.loop_metrics", description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--week", type=date.fromisoformat, help="any date in the week to report (YYYY-MM-DD)")
    group.add_argument("--weeks", type=_weeks, help="report the N most recent complete weeks, oldest first")
    parser.add_argument("--json", action="store_true", help="print a JSON array instead of text")
    args = parser.parse_args(argv)

    last_complete = monday(today or datetime.now(UTC).date()) - timedelta(days=7)
    if args.week:
        weeks = [monday(args.week)]
    else:
        count = args.weeks or 1
        weeks = [last_complete - timedelta(days=7 * offset) for offset in reversed(range(count))]

    with session_factory() as db:
        rows = [loop_metrics(db, week) for week in weeks]
        db.rollback()

    print(json.dumps(rows, indent=2) if args.json else "\n".join(_line(row) for row in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
