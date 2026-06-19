"""
easyworship_control.py
-----------------------
GUI automation layer that sends a parsed scripture reference to EasyWorship.
"""

import logging
import platform
import time
from typing import Optional, Tuple

import pyautogui

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# IDENTIFY EASYWORSHIP (Updated from "Notepad")
EW_WINDOW_TITLE = "EasyWorship"

# --- Calibrated click points ---
SCRIPTURES_TAB_POS: Optional[Tuple[int, int]] = None
SEARCH_BOX_POS: Optional[Tuple[int, int]] = (74, 801)
FIRST_RESULT_POS: Optional[Tuple[int, int]] = (781, 835)
PLAY_BUTTON_POS: Optional[Tuple[int, int]] = (1889, 753)

GO_LIVE_METHOD = "enter"
SEARCH_WAIT_SEC = 0.6

# SLOWED DOWN TYPING SPEED TO PREVENT GLITCHING
TYPE_INTERVAL = 0.05
FOCUS_SETTLE_SEC = 0.25

# ---------------------------------------------------------------------------
# Platform-specific window management
# ---------------------------------------------------------------------------

def _get_ew_window():
    system = platform.system()
    if system == "Windows":
        try:
            import pygetwindow as gw
            wins = gw.getWindowsWithTitle(EW_WINDOW_TITLE)
            if wins:
                return wins[0]
        except ImportError:
            logger.warning("pygetwindow not installed — window focus unavailable.")
        return None
    return None

def _bring_to_front(window) -> bool:
    system = platform.system()
    if system == "Windows":
        try:
            if window.isMinimized:
                window.restore()
            window.activate()
            time.sleep(FOCUS_SETTLE_SEC)
            return True
        except Exception as e:
            logger.error("Failed to activate EasyWorship window: %s", e)
            return False
    return False

def _verify_focus(expected_title_substring: str) -> bool:
    system = platform.system()
    if system == "Windows":
        try:
            import pygetwindow as gw
            active = gw.getActiveWindow()
            if active is None or not active.title:
                return False
            return expected_title_substring.lower() in active.title.lower()
        except Exception as e:
            logger.error("Could not verify active window: %s", e)
            return False
    return False

# ---------------------------------------------------------------------------
# Main automation function
# ---------------------------------------------------------------------------

def send_to_easyworship(scripture: str) -> bool:
    logger.info("Sending to EasyWorship: %s", scripture)

    if SEARCH_BOX_POS is None:
        print(f"\n[SCRIPTURE READY — not calibrated yet] {scripture}\n")
        return False

    window = _get_ew_window()
    if window is None:
        print(f"\n[SCRIPTURE READY — EasyWorship not found] {scripture}\n")
        return False

    if not _bring_to_front(window):
        print(f"\n[SCRIPTURE READY — could not focus window] {scripture}\n")
        return False

    if not _verify_focus(EW_WINDOW_TITLE):
        print(f"\n[SCRIPTURE READY — focus could not be verified] {scripture}\n")
        return False

    try:
        if SCRIPTURES_TAB_POS is not None:
            pyautogui.click(*SCRIPTURES_TAB_POS)
            time.sleep(0.2)

        pyautogui.click(*SEARCH_BOX_POS)
        time.sleep(0.15)

        if not _verify_focus(EW_WINDOW_TITLE):
            print(f"\n[SCRIPTURE READY — aborted after click, focus check failed] {scripture}\n")
            return False

        # CLEAR EXISTING TEXT (Slowed down to ensure it deletes properly)
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.1)
        pyautogui.press("delete")
        time.sleep(0.1)

        # TYPE SCRIPTURE
        pyautogui.write(scripture, interval=TYPE_INTERVAL)
        time.sleep(SEARCH_WAIT_SEC)

        # SEND IT LIVE
        if GO_LIVE_METHOD == "enter":
            pyautogui.press("enter")
        elif GO_LIVE_METHOD == "double_click_result":
            pyautogui.click(*FIRST_RESULT_POS, clicks=2, interval=0.1)
        elif GO_LIVE_METHOD == "click_play_button":
            pyautogui.click(*PLAY_BUTTON_POS)

        logger.info("Scripture sent live: %s", scripture)
        return True

    except Exception as e:
        logger.error("PyAutoGUI error: %s", e)
        print(f"\n[SCRIPTURE READY — GUI error] {scripture}\n")
        return False

if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    test_ref = "John 3:16"
    print(f"Attempting to send '{test_ref}' to EasyWorship in 3 seconds…")
    time.sleep(3)
    result = send_to_easyworship(test_ref)