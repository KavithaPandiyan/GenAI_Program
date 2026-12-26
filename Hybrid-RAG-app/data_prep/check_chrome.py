"""Step 2: connect to the Chrome that is already open (Kavitha P profile)."""
from playwright.sync_api import sync_playwright

PROFILE = "Profile 1"          # Kavitha P
PAGE = "paddy/Schemes.html"

with sync_playwright() as p:
    print("Connecting... go to Chrome, select the Schemes tab and approve.")
    browser = p.chromium.connect_over_cdp(
        f"extension://chrome/{PROFILE}",
        no_defaults=True,      # keep my Chrome settings as they are
        timeout=120_000,       # 2 minutes to approve
    )

    tabs = [t for c in browser.contexts for t in c.pages]
    page = next((t for t in tabs if PAGE in t.url), None)

    if page is None:
        print(f"Connected, but the Schemes tab was not shared ({len(tabs)} tab(s) shared).")
    else:
        text = page.locator("body").inner_text()
        print("Connected!")
        print("Title          :", page.title())
        print("URL            :", page.url)
        print("Tables         :", page.locator("table").count())
        print("State section  :", "State Level Schemes" in text)
        print("Central section:", "Central Schemes" in text)