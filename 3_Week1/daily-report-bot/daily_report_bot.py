# =====================================================================
#  GEN AI ARCHITECT PROGRAM - ASSIGNMENT 1: DAILY REPORT BOT (STOCK PRICE)
#  Built with : Python + PyAutoGUI (+ pyperclip for the clipboard)
#  Job        : Opens Chrome, copies today's TCS share price from Google
#               Finance, opens Excel, types a new row
#               (date & time | stock | price | comment), saves the file as
#               daily_report_YYYY-MM-DD.xlsx and saves a screenshot.
#  How to run : python daily_report_bot.py   (don't touch mouse/keyboard!)
#  Emergency  : move the mouse to any screen corner to stop the bot
#
#  TIMING AND FOCUS (the "think it through" part of the assignment)
#  - Instead of only fixed sleeps, the bot WAITS for things to happen:
#      * waits until a Chrome / Excel / Save As window is really open
#      * brings that window to the front before typing (focus)
#      * waits until the .xlsx file really exists on disk after saving
#  - Every wait has a time limit, so a slow PC gets more time but the bot
#    never waits forever; it prints a clear message instead.
# =====================================================================


# ---------------------------------------------------------------------
#  SECTION 1: IMPORTS AND SETTINGS
# ---------------------------------------------------------------------
import re                       # find the price and % change in the page text
import subprocess               # start Chrome / Excel with the Windows "start" command
import sys                      # stop the program with a clear message
import time                     # waits between steps
from datetime import datetime   # today's date & time, generated at run time
from pathlib import Path        # file paths

import pyautogui                # controls the real mouse and keyboard
import pyperclip                # reads / writes the clipboard

pyautogui.FAILSAFE = True       # mouse to a corner = stop immediately
pyautogui.PAUSE = 0.5           # wait 0.5 s after every PyAutoGUI action

# Which stock to track. Change these two lines for another company,
# e.g. "INFY:NSE" / "Infosys", "RELIANCE:NSE" / "Reliance".
STOCK_CODE = "TCS:NSE"
COMPANY = "Tata Consultancy Services"
URL = f"www.google.com/finance/quote/{STOCK_CODE}"

NOW = datetime.now()                         # taken once, at run time
TODAY = NOW.strftime("%Y-%m-%d")             # e.g. 2026-12-08
TIMESTAMP = NOW.strftime("%Y-%m-%d %H:%M:%S")

# Did you turn OFF Excel's Start screen (File > Options > General)?
#   True  -> Excel opens straight to a blank sheet, no key press needed
#   False -> the bot presses Esc to leave the Start screen
EXCEL_START_SCREEN_OFF = True

OUTPUT_DIR = Path(__file__).parent           # save next to this script
EXCEL_FILE = OUTPUT_DIR / f"daily_report_{TODAY}.xlsx"
SCREENSHOT_FILE = OUTPUT_DIR / f"daily_report_{TODAY}.png"


# ---------------------------------------------------------------------
#  SECTION 2: HELPERS (opening apps, waiting, focus, typing)
# ---------------------------------------------------------------------
def stop(message):
    """Print a clear message and end the program (no crash trace)."""
    print(f"\nSTOPPED: {message}")
    sys.exit(1)


# Rules for recognising each window by its title bar text
IS_CHROME = lambda t: t.endswith("Google Chrome")
# A real workbook window is titled like "Book1 - Excel" (Excel's loading
# splash has no " - " part, so it is not mistaken for the workbook).
IS_EXCEL = lambda t: t.endswith(" - Excel") and "Visual Studio Code" not in t
IS_SAVE_AS = lambda t: t.startswith("Save As")


def visible_titles():
    """Titles of all windows that are really on screen (for error messages)."""
    return [w.title for w in pyautogui.getAllWindows()
            if w.title and w.visible and w.width > 0]


def wait_for_window(match, name, timeout=20):
    """
    Wait until a VISIBLE window whose title passes the 'match' rule is open,
    then bring it to the front. Stops the bot with a clear message if it
    never appears, listing the windows that WERE open (easy to debug).
    """
    end = time.time() + timeout
    while time.time() < end:
        for win in pyautogui.getAllWindows():
            if win.title and win.visible and win.width > 0 and match(win.title):
                try:
                    if win.isMinimized:
                        win.restore()
                    win.activate()      # give it keyboard focus
                except Exception:
                    pass                # Windows sometimes reports a harmless error here
                time.sleep(1)
                return win
        time.sleep(0.5)
    stop(f"{name} window not found within {timeout} s.\n"
         f"Open windows were: {visible_titles()}")


def open_app(command, match, name, timeout=30, settle=0):
    """
    Open an app with the Windows 'start' command (same as typing it in the
    terminal), wait until its window is on screen, then give it 'settle'
    extra seconds to finish loading before the bot starts typing.
    """
    subprocess.Popen(f"start {command}", shell=True)
    wait_for_window(match, name, timeout)
    time.sleep(settle)


def wait_for_file(path, timeout=15):
    """Wait until a file really exists on disk."""
    end = time.time() + timeout
    while time.time() < end:
        if path.exists():
            return True
        time.sleep(0.5)
    return False


def put_value(text):
    """
    Put one value in the current cell.
    - Normal letters and numbers are TYPED, so you see them appear.
    - Text with symbols pyautogui can't type (like the ₹ sign) is PASTED,
      then Esc clears Excel's "marching ants" so the next key works normally.
    """
    if text.isascii():
        pyautogui.write(text, interval=0.03)
    else:
        paste_text(text)
        pyautogui.press("esc")


def paste_text(text):
    """Type any text by pasting it. pyautogui.write() can't type the ₹ sign."""
    pyperclip.copy(text)
    pyautogui.hotkey("ctrl", "v")


# ---------------------------------------------------------------------
#  SECTION 3: TEXT LOGIC (no mouse / keyboard here, easy to test)
# ---------------------------------------------------------------------
def extract_price(page_text):
    """
    The copied page has MANY numbers. The current price is the first
    rupee amount after the company name, followed by the % change.
    Returns (price, change) e.g. ("₹2,667.10", "+0.09%"), or (None, None).
    """
    start = page_text.find(COMPANY)
    text = page_text[start:] if start != -1 else page_text   # fall back to whole page

    price = re.search(r"₹\s?[\d,]+(?:\.\d+)?", text)
    if not price:
        return None, None
    after_price = text[price.end():]
    change = re.search(r"[+-]?\d+(?:\.\d+)?%", after_price)
    return price.group().replace(" ", ""), (change.group() if change else None)


def make_comment(change):
    """My own short comment, based on today's % change."""
    if change is None:
        return "Price change not available"
    pct = float(change.rstrip("%"))
    if pct >= 2:
        return "Strong rise today, watch for profit booking"
    if pct > 0:
        return "Slightly up today, stable trend"
    if pct == 0:
        return "No change today"
    if pct > -2:
        return "Slightly down today, no panic"
    return "Sharp fall today, review the position"


# ---------------------------------------------------------------------
#  SECTION 4: STEP 1 - FETCH THE STOCK PRICE FROM CHROME
# ---------------------------------------------------------------------
def fetch_stock():
    print("1/4 Opening Chrome...")
    open_app("chrome", IS_CHROME, "Chrome", settle=1)
    pyautogui.hotkey("ctrl", "t")       # new tab, so other tabs stay safe
    time.sleep(2)                       # wait for the new tab to be ready
    pyautogui.hotkey("ctrl", "l")       # put the cursor in the address bar
    time.sleep(0.5)
    paste_text(URL)                     # paste the whole address at once
    pyautogui.press("enter")
    time.sleep(6)                       # finance pages are heavier, wait longer

    for attempt in range(3):            # retry if the page loads slowly
        pyperclip.copy("")              # empty the clipboard first
        pyautogui.click(960, 600)       # click the page so it has focus
        pyautogui.hotkey("ctrl", "a")   # select all text on the page
        pyautogui.hotkey("ctrl", "c")
        time.sleep(1)
        price, change = extract_price(pyperclip.paste())
        if price:
            pyautogui.click(960, 600)   # clear the blue selection
            return price, change
        print(f"    Price not found (try {attempt + 1}), waiting...")
        time.sleep(3)
    return None, None


# ---------------------------------------------------------------------
#  SECTION 5: STEP 2 - WRITE THE ROW IN EXCEL
# ---------------------------------------------------------------------
def fill_excel(stock_data, comment):
    print("2/4 Opening Excel...")
    open_app("excel", IS_EXCEL, "Excel", timeout=40, settle=6)   # Excel is slow

    if not EXCEL_START_SCREEN_OFF:
        pyautogui.press("esc")              # leave the Start screen -> blank workbook
        time.sleep(3)
    wait_for_window(IS_EXCEL, "Excel", 15)  # make sure Excel has focus
    pyautogui.hotkey("ctrl", "home")         # go to cell A1

    # Header row, then the data row.
    rows = [
        ["Date & Time", "Stock", "Price (Change)", "Comment"],
        [TIMESTAMP, STOCK_CODE, stock_data, comment],
    ]
    # Type the cells like a person: Tab = next cell. At the end of a row,
    # Home goes back to column A and Down moves to the next row.
    for row in rows:
        for value in row:
            put_value(value)
            pyautogui.press("tab")
        pyautogui.press("home")
        pyautogui.press("down")

    # Make columns wide enough to read: select all, then Alt+H, O, I (AutoFit)
    pyautogui.hotkey("ctrl", "a")
    pyautogui.press(["alt", "h", "o", "i"])
    pyautogui.hotkey("ctrl", "home")


# ---------------------------------------------------------------------
#  SECTION 6: STEP 3 - SAVE WITH TODAY'S DATE
# ---------------------------------------------------------------------
def save_excel():
    print(f"3/4 Saving {EXCEL_FILE.name}...")
    # (The old report was already removed in main() before Excel opened.)
    pyautogui.press("f12")                    # Save As dialog
    wait_for_window(IS_SAVE_AS, "Save As dialog", 15)
    paste_text(str(EXCEL_FILE))               # full path in the File name box
    pyautogui.press("enter")

    # Wait until the file is really written, instead of guessing a time
    if not wait_for_file(EXCEL_FILE, 15):
        stop(f"{EXCEL_FILE.name} was not saved. Check the Excel window.")
    time.sleep(1)


# ---------------------------------------------------------------------
#  SECTION 7: STEP 4 - SCREENSHOT OF THE FINAL SHEET
# ---------------------------------------------------------------------
def take_screenshot():
    print(f"4/4 Taking screenshot {SCREENSHOT_FILE.name}...")
    wait_for_window(IS_EXCEL, "Excel", 10)    # Excel in front for the screenshot
    time.sleep(1)
    pyautogui.screenshot(str(SCREENSHOT_FILE))
    time.sleep(1)
    pyautogui.hotkey("ctrl", "w")             # close the workbook so the file isn't locked


# ---------------------------------------------------------------------
#  SECTION 8: RUN EVERYTHING
# ---------------------------------------------------------------------
def remove_old_report():
    """Delete today's old report first, so Excel never asks 'Replace file?'."""
    for f in (EXCEL_FILE, SCREENSHOT_FILE):
        if f.exists():
            try:
                f.unlink()
            except PermissionError:
                stop(f"{f.name} is open in another program. Close Excel and run again.")


def main():
    print("Bot starts in 3 seconds. Don't touch the mouse or keyboard!")
    print("(Emergency stop: move the mouse to a screen corner.)")
    time.sleep(3)

    remove_old_report()                       # check before any clicking starts

    price, change = fetch_stock()
    if price:
        stock_data = f"{price} ({change})" if change else price
    else:
        stock_data = "Price not available"
    comment = make_comment(change)
    print(f"    {STOCK_CODE}: {stock_data}  |  Comment: {comment}")

    fill_excel(stock_data, comment)
    save_excel()
    take_screenshot()

    # Final check: did the files really get saved?
    for f in (EXCEL_FILE, SCREENSHOT_FILE):
        status = "saved" if f.exists() else "NOT FOUND"
        print(f"    {f.name}: {status}")
    print(f"Done! Files are in: {OUTPUT_DIR}")


if __name__ == "__main__":
    try:
        main()
    except pyautogui.FailSafeException:
        print("\nStopped: mouse moved to a corner (fail-safe).")