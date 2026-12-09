# =====================================================================
#  WEEK 1 - DAY 3 - TASK 1: CAPTURE A LIVE CRICKET SCORE WITH PLAYWRIGHT
#  Built with : Python + Playwright (sync API)
#  Job        : Opens Cricbuzz, WAITS for the live score card to appear,
#               prints the score, and saves a screenshot as score.png
#  How to run : python cricbuzz_score.py
#  Viewing    : in headed mode the browser stays open KEEP_OPEN_SECONDS (45 s)
#               at the end, with the live card outlined in red
# =====================================================================
#
#  HOW I FOUND THE SELECTOR (Inspect + Console)
#  - Every match card is a link to /live-cricket-scores/...
#  - But a[href*="/live-cricket-scores/"] ALSO matched the small links in the
#    top "MATCHES" strip, so it returned "AUS vs NZ - AUS opt to bat".
#  - A live card's status line ("Day 1: Lunch Break") has the class
#    text-cbLive, so :has(.text-cbLive) keeps ONLY cards with a live status.
#
#  WHY NO time.sleep()
#  - The score arrives later through JavaScript. A fixed sleep(5) fails on
#    a slow day. wait_for() waits exactly until the element is visible
#    (and gives up with a clear message after TIMEOUT_MS).
# =====================================================================


# ---------------------------------------------------------------------
#  SECTION 1: IMPORTS AND SETTINGS
# ---------------------------------------------------------------------
from playwright.sync_api import sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

URL = "https://www.cricbuzz.com/"

# Any match card on the home page (live, upcoming or finished)
ANY_MATCH_CARD = 'a[href*="/live-cricket-scores/"]'
# Only cards that contain a live status line
LIVE_MATCH_CARD = 'a[href*="/live-cricket-scores/"]:has(.text-cbLive)'

HEADLESS = False          # False = watch the browser; True = run invisibly
TIMEOUT_MS = 20_000       # wait up to 20 seconds for an element
SCREENSHOT = "score.png"
KEEP_OPEN_SECONDS = 10    # keep the browser open at the end (headed mode only)


# ---------------------------------------------------------------------
#  SECTION 2: HELPERS
# ---------------------------------------------------------------------
def clean_lines(text):
    """Turn the card's text into neat lines, dropping empty ones."""
    return [line.strip() for line in text.splitlines() if line.strip()]


# ---------------------------------------------------------------------
#  SECTION 3: MAIN SCRIPT
# ---------------------------------------------------------------------
def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS)
        page = browser.new_page(viewport={"width": 1366, "height": 900})

        print("Opening Cricbuzz...")
        # "domcontentloaded" = don't wait for every ad to finish loading
        page.goto(URL, wait_until="domcontentloaded", timeout=60_000)

        # Step 1: wait until the match cards exist on the page at all.
        # ">> visible=true" skips hidden copies of the same element.
        try:
            page.locator(f"{ANY_MATCH_CARD} >> visible=true").first.wait_for(
                state="visible", timeout=TIMEOUT_MS)
        except PlaywrightTimeoutError:
            print("Could not load the match list from Cricbuzz. Check your internet and try again.")
            page.screenshot(path=SCREENSHOT)
            print(f"saved {SCREENSHOT} (to show what the page looked like)")
            browser.close()
            return

        # Step 2: wait for a LIVE card. If none appears, say so instead of crashing.
        live_card = page.locator(f"{LIVE_MATCH_CARD} >> visible=true").first
        try:
            live_card.wait_for(state="visible", timeout=TIMEOUT_MS)
        except PlaywrightTimeoutError:
            print("No live match right now.")
            # Still useful: show the latest match on the home page
            latest = page.locator(f"{ANY_MATCH_CARD} >> visible=true").nth(0)
            print("Latest on Cricbuzz:", " | ".join(clean_lines(latest.inner_text())))
            page.screenshot(path=SCREENSHOT)
            print(f"saved {SCREENSHOT}")
            if not HEADLESS:
                page.wait_for_timeout(KEEP_OPEN_SECONDS * 1000)
            browser.close()
            return

        # Step 3: read and print the live score card
        lines = clean_lines(live_card.inner_text())
        print()
        for line in lines:
            print(line)
        print()

        # Step 4: screenshot - scroll the card into view first so it's in the picture
        live_card.scroll_into_view_if_needed()

        # Draw a red box around the live card so it stands out in the video
        live_card.evaluate("el => el.style.outline = '4px solid red'")

        page.screenshot(path=SCREENSHOT)
        print(f"saved {SCREENSHOT}")

        # Keep the window open for viewers. This is NOT waiting for the score
        # (that was done above with wait_for). Only in headed mode: in headless
        # mode nobody can see the browser, so there's no reason to wait.
        if not HEADLESS:
            print(f"Keeping the browser open for {KEEP_OPEN_SECONDS} seconds...")
            page.wait_for_timeout(KEEP_OPEN_SECONDS * 1000)

        browser.close()


# ---------------------------------------------------------------------
#  SECTION 4: START HERE
# ---------------------------------------------------------------------
if __name__ == "__main__":
    main()