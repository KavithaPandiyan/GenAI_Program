"""
STEP 1 - database.py
Job: open the SQLite database and create the `urls` table if it does not exist.
SQLite is just ONE file (data/urls.db). No server to install.
"""
import sqlite3
from pathlib import Path

# data/urls.db sits next to the backend folder, inside the project root
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "urls.db"


def get_connection():
    """Open a connection. row_factory lets us read rows like dicts: row["long_url"]."""
    DB_PATH.parent.mkdir(exist_ok=True)          # make sure data/ exists
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def create_table():
    """Run once when the app starts. IF NOT EXISTS = safe to run many times."""
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS urls (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            short_code  TEXT    NOT NULL UNIQUE,   -- UNIQUE also creates an index = fast lookup
            long_url    TEXT    NOT NULL,
            clicks      INTEGER NOT NULL DEFAULT 0,
            created_at  TEXT    NOT NULL,
            expires_at  TEXT                       -- NULL means never expires
        )
        """
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    # Test this file alone:  python backend/database.py
    create_table()
    print("Table ready at", DB_PATH)
