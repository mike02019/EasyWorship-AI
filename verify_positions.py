"""
verify_positions.py
--------------------
Visual sanity check for the coordinates saved in easyworship_control.py.

Takes a screenshot of your current screen, draws a marker on each of the
three saved click points (search box, first result, play button), and
saves it as calibration_check.png in this folder. Open that image and
confirm each marker actually lands on the right spot in EasyWorship
BEFORE trusting these coordinates during a live service.

Run this with EasyWorship open and visible (not minimized), in the SAME
position/size it was in when you ran calibrate_click.py.

Usage:
    python verify_positions.py
"""

import time
from PIL import ImageDraw
import pyautogui

from easyworship_control import (
    SEARCH_BOX_POS,
    FIRST_RESULT_POS,
    PLAY_BUTTON_POS,
)

POINTS = [
    ("SEARCH_BOX_POS", SEARCH_BOX_POS, "red"),
    ("FIRST_RESULT_POS", FIRST_RESULT_POS, "lime"),
    ("PLAY_BUTTON_POS", PLAY_BUTTON_POS, "cyan"),
]


def main():
    print("Taking a screenshot in 2 seconds — make sure EasyWorship is visible...")
    time.sleep(2)

    img = pyautogui.screenshot()
    draw = ImageDraw.Draw(img)

    radius = 14
    any_set = False
    for name, pos, color in POINTS:
        if pos is None:
            print(f"  Skipping {name} (not set yet in easyworship_control.py)")
            continue
        any_set = True
        x, y = pos
        draw.ellipse(
            [x - radius, y - radius, x + radius, y + radius],
            outline=color, width=4,
        )
        draw.line([x - radius - 6, y, x + radius + 6, y], fill=color, width=2)
        draw.line([x, y - radius - 6, x, y + radius + 6], fill=color, width=2)
        draw.text((x + radius + 6, y - 8), name, fill=color)

    if not any_set:
        print("Nothing to check — run calibrate_click.py first.")
        return

    out_path = "calibration_check.png"
    img.save(out_path)
    print(f"\nSaved {out_path} in this folder.")
    print("Open it and confirm:")
    print("  red circle   -> sits exactly on the Scripture search box")
    print("  green circle -> sits exactly on the first search result row")
    print("  cyan circle  -> sits exactly on the Play / Go-Live button")
    print("If any circle is off-target, re-run calibrate_click.py for that point.")


if __name__ == "__main__":
    main()
