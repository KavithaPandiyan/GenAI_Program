import time
import pyautogui
import pyperclip

pyautogui.FAILSAFE = True      # mouse to a corner = emergency stop
pyautogui.PAUSE = 0.5          # small wait after every action

URL = "wttr.in/Chennai?format=3"   # one plain line, e.g. "Chennai: ☀️ +29°C"


def open_app(name, wait_seconds):
    """Open an app from the Start menu, like a person would."""
    pyautogui.press("win")              # open Start
    time.sleep(1)
    pyautogui.write(name, interval=0.05)
    time.sleep(1)                       # let Windows search finish
    pyautogui.press("enter")
    time.sleep(wait_seconds)            # wait for the app to open


def fetch_weather():
    """Open Chrome, load the site, copy the text, return it."""
    open_app("chrome", 4)
    pyautogui.hotkey("ctrl", "t")       # new tab, so your other tabs stay safe
    pyautogui.write(URL, interval=0.03)
    pyautogui.press("enter")
    time.sleep(4)                       # wait for the page to load

    for attempt in range(3):            # retry if the page was slow
        pyperclip.copy("")              # empty the clipboard first
        pyautogui.click(960, 540)       # click the page so it has focus
        pyautogui.hotkey("ctrl", "a")   # select all text on the page
        pyautogui.hotkey("ctrl", "c")   # copy it
        time.sleep(1)
        data = pyperclip.paste().strip()
        if data:
            return data
        print(f"Nothing copied (try {attempt + 1}), waiting...")
        time.sleep(3)
    return "Data not available"


print("Starting in 3 seconds... don't touch the mouse!")
time.sleep(3)
weather = fetch_weather()
print("Fetched:", weather)