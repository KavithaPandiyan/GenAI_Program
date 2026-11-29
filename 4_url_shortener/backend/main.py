"""
STEP 4 - main.py  (the FastAPI app)
Run from the project root:   uvicorn backend.main:app --reload
Then open:                   http://127.0.0.1:8000/docs
"""
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse

from backend.database import create_table, get_connection
from backend.models import LinkStats, ShortenRequest, ShortenResponse
from backend.utils import is_valid_alias, is_valid_url, make_code

BASE_URL = "http://127.0.0.1:8000"


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_table()          # runs once when the server starts
    yield


app = FastAPI(title="URL Shortener", lifespan=lifespan)


def row_to_stats(row) -> LinkStats:
    return LinkStats(
        short_code=row["short_code"],
        short_url=f"{BASE_URL}/{row['short_code']}",
        long_url=row["long_url"],
        clicks=row["clicks"],
        created_at=row["created_at"],
        expires_at=row["expires_at"],
    )


@app.get("/")
def home():
    return {"message": "URL Shortener API is running. Go to /docs"}


# ---------- 1. CREATE a short link (write path) ----------
@app.post("/shorten", response_model=ShortenResponse)
def shorten(req: ShortenRequest):
    if not is_valid_url(req.long_url):
        raise HTTPException(status_code=400, detail="URL must start with http:// or https://")

    created_at = datetime.now()
    expires_at = None
    if req.expires_in_days:
        expires_at = (created_at + timedelta(days=req.expires_in_days)).isoformat(timespec="seconds")

    conn = get_connection()
    try:
        if req.custom_alias:
            if not is_valid_alias(req.custom_alias):
                raise HTTPException(400, "Alias: 3-30 letters, digits, - or _ only")
            code = req.custom_alias
        else:
            # Pick random codes until we find one that is not used (collisions are very rare)
            code = make_code()
            while conn.execute("SELECT 1 FROM urls WHERE short_code = ?", (code,)).fetchone():
                code = make_code()

        conn.execute(
            "INSERT INTO urls (short_code, long_url, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (code, req.long_url, created_at.isoformat(timespec="seconds"), expires_at),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        # UNIQUE rule in the table stops duplicate aliases
        raise HTTPException(status_code=409, detail=f"Alias '{code}' is already taken")
    finally:
        conn.close()

    return ShortenResponse(short_code=code, short_url=f"{BASE_URL}/{code}", long_url=req.long_url)


# ---------- 2. LIST and STATS (put BEFORE /{short_code} so they are not treated as codes) ----------
@app.get("/links", response_model=list[LinkStats])
def list_links():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM urls ORDER BY id DESC").fetchall()
    conn.close()
    return [row_to_stats(r) for r in rows]


@app.get("/stats/{short_code}", response_model=LinkStats)
def stats(short_code: str):
    conn = get_connection()
    row = conn.execute("SELECT * FROM urls WHERE short_code = ?", (short_code,)).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Short link not found")
    return row_to_stats(row)


# ---------- 3. REDIRECT (read path - the most used endpoint) ----------
@app.get("/{short_code}")
def redirect(short_code: str):
    conn = get_connection()
    row = conn.execute("SELECT * FROM urls WHERE short_code = ?", (short_code,)).fetchone()
    if row is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Short link not found")

    if row["expires_at"] and datetime.now() > datetime.fromisoformat(row["expires_at"]):
        conn.close()
        raise HTTPException(status_code=410, detail="This short link has expired")

    conn.execute("UPDATE urls SET clicks = clicks + 1 WHERE short_code = ?", (short_code,))
    conn.commit()
    conn.close()
    # 307 = temporary redirect: the browser asks us every time, so every click is counted
    return RedirectResponse(url=row["long_url"], status_code=307)
