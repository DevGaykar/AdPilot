import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DB = Path(__file__).with_name(".copilot-usage.sqlite3")


def usage(reserve=False):
    """Serialize reservations across server workers. Store counts only."""
    try:
        limit = max(0, int(os.getenv("COPILOT_DAILY_CALLS", "20")))
    except ValueError:
        limit = 0
    day = datetime.now(timezone.utc).date().isoformat()
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS calls(day TEXT PRIMARY KEY, n INTEGER)")
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT n FROM calls WHERE day=?", (day,)).fetchone()
        used = row[0] if row else 0
        if reserve:
            if used >= limit:
                raise OverflowError
            used += 1
            db.execute("INSERT OR REPLACE INTO calls VALUES (?,?)", (day, used))
    return {"limit": limit, "remaining": max(0, limit-used)}
