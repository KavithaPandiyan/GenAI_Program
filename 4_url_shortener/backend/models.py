"""
STEP 3 - models.py
Job: describe the SHAPE of data going in and out of the API (Pydantic).
FastAPI uses these to check the request and to build the /docs page.
"""
from typing import Optional
from pydantic import BaseModel


class ShortenRequest(BaseModel):          # what the user SENDS to POST /shorten
    long_url: str
    custom_alias: Optional[str] = None    # optional
    expires_in_days: Optional[int] = None # optional, e.g. 7


class ShortenResponse(BaseModel):         # what the API SENDS BACK
    short_code: str
    short_url: str
    long_url: str


class LinkStats(BaseModel):               # used by /stats and /links
    short_code: str
    short_url: str
    long_url: str
    clicks: int
    created_at: str
    expires_at: Optional[str] = None
