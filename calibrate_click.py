"""
calibrate_click.py
-------------------
One-time helper to find the exact screen coordinates of EasyWorship's
Scripture search box (and the first search result / Play button) on YOUR
monitor, with YOUR window layout.

Why this exists: EasyWorship has no keyboard shortcut to jump focus into
the search box, so easyworship_control.py has to click there instead.
Screen coordinates are different on every machine, so run this once and
paste the printed numbers into the CONFIG block at the top of
easyworship_control.py.

How capture works
------------------
For each point: first move your mouse at least ~40px away from wherever
it currently is (this proves you've actually started moving toward the
target, instead of the script just grabbing your starting position).
Once it sees that movement, it waits until your mouse has been
COMPLETELY STILL for ~0.6 seconds before locking in the position.

Usage:
    python calibrate_click.py

Before running: open EasyWorship and arrange it the way it will look
during an actual service (normally maximized, with the Scriptures tab
already selected). If you later move/resize the window, re-run this.
"""

import math
import time
import pyautogui

MOVE_THRESHOLD_PX = 40
STABLE_SECONDS = 0.6
TIMEOUT_SECONDS = 15.0


def capture(label: str):
    print(f"\n>>> Move your mouse to: {label}")
    print("    Take your time getting there, then hold still.")

    start_pos = pyautogui.position()
    moved_away = False
    last_pos = start_pos
    stable_since = None
    start = time.monotonic()
    pos = start_pos

    while True:
        time.sleep(0.05)
        pos = pyautogui.position()
        now = time.monotonic()

        if now - start >= TIMEOUT_SECONDS:
            print("\n    (timed out — using current position)")
            break

        if not moved_away:
            dist = math.hypot(pos[0] - start_pos[0], pos[1] - start_pos[1])
            print(f"    waiting for you to start moving the mouse...   ", end="\r")
            if dist >= MOVE_THRESHOLD_PX:
                moved_away = True
                last_pos = pos
                stable_since = now
            continue

        if pos != last_pos:
            last_pos = pos
            stable_since = now

        stable_for = now - stable_since
        print(
            f"    pos=({pos[0]:4d}, {pos[1]:4d})  steady for {stable_for:0.1f}s   ",
            end="\r",
        )
        if stable_for >= STABLE_SECONDS:
            break

    x, y = int(pos[0]), int(pos[1])
    print(f"\n    Captured {label}: ({x}, {y})")
    return x, y


def main():
    print("=" * 60)
    print("EasyWorship click-point calibration")
    print("=" * 60)
    print("Switch to EasyWorship now — starting in 3 seconds...")
    for i in (3, 2, 1):
        print(f"  {i}...")
        time.sleep(1)
    print()

    search_box = capture("the Scripture SEARCH BOX (where you'd type a reference)")
    first_result = capture("the FIRST result in the search results list")
    play_button = capture("the PLAY / Go-Live button next to the search box")

    print("\n" + "=" * 60)
    print("Paste these into the CONFIG block of easyworship_control.py:")
    print("=" * 60)
    print(f"SEARCH_BOX_POS    = {search_box}")
    print(f"FIRST_RESULT_POS  = {first_result}")
    print(f"PLAY_BUTTON_POS   = {play_button}")
    print(
        "\nNow run 'python verify_positions.py' to double-check these "
        "visually before relying on them live."
    )


if __name__ == "__main__":
    main()
