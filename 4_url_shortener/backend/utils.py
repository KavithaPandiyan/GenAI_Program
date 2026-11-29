"""
STEP 2 - utils.py
Job: small helper functions with no web or database code mixed in.
  - make_code(): create a random 6-character short code
  - is_valid_url(): check the URL starts with http:// or https://
  - is_valid_alias(): check a custom alias only uses safe characters
"""
import secrets
import string
from urllib.parse import urlparse

# Base62 = a-z (26) + A-Z (26) + 0-9 (10) = 62 characters
CHARS = string.ascii_letters + string.digits
CODE_LENGTH = 6   # 62^6 = about 56.8 billion possible codes


def make_code(length: int = CODE_LENGTH) -> str:
    """secrets.choice is like random.choice but not predictable (safer)."""
    return "".join(secrets.choice(CHARS) for _ in range(length))


def is_valid_url(url: str) -> bool:
    parts = urlparse(url)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def is_valid_alias(alias: str) -> bool:
    """Allow letters, digits, - and _ ; 3 to 30 characters."""
    allowed = set(CHARS + "-_")
    return 3 <= len(alias) <= 30 and all(ch in allowed for ch in alias)


if __name__ == "__main__":
    # Test this file alone:  python backend/utils.py
    print(make_code(), make_code())
    print(is_valid_url("https://google.com"), is_valid_url("google"))
    print(is_valid_alias("my-resume"), is_valid_alias("a b"))
