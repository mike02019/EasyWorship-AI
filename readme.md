# EasyWorship Scripture Automation

Real-time microphone → Bible reference detection → EasyWorship live display.
Runs fully **offline** for speech recognition — no cloud API calls required
for the listening/detection part.

---

## Project Structure

```
EasyWorship-AI/
├── main.py                  # Entry point — run this
├── audio_listener.py        # Mic capture + faster-whisper STT
├── scripture_parser.py      # Spoken text → "Book Chapter:Verse"
├── easyworship_control.py   # Click/keyboard automation → EasyWorship
├── calibrate_click.py       # One-time helper: find your screen coordinates
├── verify_positions.py      # Visual check: screenshot with markers on each point
├── mic_test.py               # Standalone mic level diagnostic
├── diagnose.py                # Full pipeline diagnostic
├── requirements.txt
└── README.md
```

---

## System Requirements

| Item | Minimum |
|------|---------|
| OS | Windows 10/11 or macOS 12+ |
| Python | 3.9 – 3.12 (3.13 also fine) |
| RAM | 4 GB (8 GB recommended) |
| CPU | Any modern x86-64 (ARM/Apple Silicon supported) |
| GPU (optional) | NVIDIA CUDA ≥ 11.8 for faster inference |
| EasyWorship | Version 6 or 7 |

---

## Installation

### Step 1 — Create a virtual environment (recommended)

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### Step 2 — Install Python dependencies

```bash
pip install -r requirements.txt
```

> **Windows users:** If `sounddevice` fails to install, first run:
> ```bash
> pip install pipwin && pipwin install pyaudio
> ```

> **macOS users:** Grant microphone access in
> *System Settings → Privacy & Security → Microphone → Terminal (or your IDE)*

### Step 3 — Download Whisper model weights

The model downloads automatically on first run. To pre-download:

```bash
python - <<'EOF'
from faster_whisper import WhisperModel
WhisperModel("base", device="cpu", compute_type="int8")
print("Model downloaded successfully.")
EOF
```

| Model | Size | Relative Speed | Relative Accuracy |
|-------|------|----------------|-------------------|
| `tiny` | ~75 MB | ★★★★★ | ★★ |
| `base` | ~145 MB | ★★★★ | ★★★ ← **recommended** |
| `small` | ~475 MB | ★★★ | ★★★★ |
| `medium` | ~1.5 GB | ★★ | ★★★★★ |

### Step 4 (Optional) — GPU acceleration

```bash
# CUDA 11.8
pip install torch --index-url https://download.pytorch.org/whl/cu118
# CUDA 12.1
pip install torch --index-url https://download.pytorch.org/whl/cu121
```

---

## Configuration

### Selecting your microphone

```bash
python main.py --list-devices
```

Then pass the index:

```bash
python main.py --device 3
```

### EasyWorship click calibration (do this before anything else)

EasyWorship has **no keyboard shortcut** that focuses its search box, so
`easyworship_control.py` clicks the search box at a screen coordinate
instead of pressing a hotkey. That coordinate is different on every
machine, so you calibrate it once:

1. Open EasyWorship and arrange it the way it'll look during a real
   service — normally maximized, Scriptures tab selected, Live output ON.
2. Run:
   ```bash
   python calibrate_click.py
   ```
   It will prompt you, one at a time, to move your mouse to: the
   Scripture search box, the first search result, and the Play/Go-Live
   button. Hold still on each one — it captures automatically once your
   mouse stops moving.
3. It prints three coordinate pairs. Paste them into the `CONFIG` block
   near the top of `easyworship_control.py`:
   ```python
   SEARCH_BOX_POS    = (x, y)
   FIRST_RESULT_POS  = (x, y)
   PLAY_BUTTON_POS   = (x, y)
   ```
4. Run `python verify_positions.py`. It screenshots EasyWorship with a
   red/green/cyan circle on each saved point and saves
   `calibration_check.png` in this folder. Open it and confirm each
   circle actually lands on the right spot before trusting it live.
5. Re-run calibration any time you move, resize, or rearrange the
   EasyWorship window — the coordinates are absolute screen pixels.

### Choosing how scriptures go live

In `easyworship_control.py`, set `GO_LIVE_METHOD` to whichever works on
your EasyWorship version:

```python
GO_LIVE_METHOD = "enter"               # press Enter (needs Live output ON)
# GO_LIVE_METHOD = "double_click_result"  # double-click the first result
# GO_LIVE_METHOD = "click_play_button"    # click the Play button
```

Test with `python easyworship_control.py` standalone and watch the
projector to see which one actually works for your setup.

---

## Safety — read this before running live

`easyworship_control.py` sends keystrokes including **Ctrl+A and Delete**
to whatever window has keyboard focus. If EasyWorship is not actually
focused when that happens (Windows can silently refuse to hand a
background process the foreground), those keystrokes go to whatever IS
focused instead — which could select-and-delete real files on your
Desktop or in File Explorer.

To guard against this, the script checks the OS-reported foreground
window **before and after** the first click, and refuses to send any
keystroke at all unless EasyWorship is confirmed focused. You'll see a
console message like:

```
[SCRIPTURE READY — focus could not be verified, nothing typed]
```

if it aborts. Do not remove these checks.

Two extra precautions worth taking:
- The first time you test a change to this script, point it at something
  disposable first — e.g. temporarily set `EW_WINDOW_TITLE = "Notepad"`,
  open Notepad, and confirm the behavior before switching back to
  `"EasyWorship"`.
- `pyautogui`'s built-in fail-safe is on by default: slamming your mouse
  into a screen corner while the script is running raises an exception
  and stops it immediately. Keep that in mind as a manual panic button
  during testing.

---

## Running

```bash
python main.py                                   # live
python main.py --dry-run                         # detect + print only, no EasyWorship
python main.py --log-level DEBUG                  # verbose
python main.py --device 2 --model base --log-level INFO
```

---

## How It Works

```
Microphone
    │
    ▼
sounddevice  (100 ms PCM blocks @ 44.1 kHz)
    │
    ▼
Silence Gate  (skip chunks with RMS < threshold)
    │
    ▼
faster-whisper  (resampled to 16 kHz → English text)
    │
    ▼
ScriptureBuffer.feed()  (rolling word window, cooldown on repeats)
    │
    ▼
scripture_parser.parse_scripture()
    │
    ▼
"John 3:16"
    │
    ▼
Pause microphone
    │
    ▼
easyworship_control.send_to_easyworship("John 3:16")
    │  1. Find EasyWorship window
    │  2. Bring to front
    │  3. VERIFY it's really focused (abort if not)
    │  4. Click search box, VERIFY focus again
    │  5. Ctrl+A → Delete → type "John 3:16"
    │  6. Go live (Enter / double-click / Play button)
    ▼
Resume microphone
```

---

## Spoken Phrase Examples

| You say | Detected as |
|---------|-------------|
| "John chapter three verse sixteen" | `John 3:16` |
| "First Corinthians thirteen one" | `1 Corinthians 13:1` |
| "Romans eight twenty eight" | `Romans 8:28` |
| "Psalm twenty three verse one" | `Psalms 23:1` |
| "Genesis one one" | `Genesis 1:1` |
| "Revelation twenty two twenty one" | `Revelation 22:21` |
| "Second Timothy three sixteen" | `2 Timothy 3:16` |
| "Ephesians two eight" | `Ephesians 2:8` |

---

## Troubleshooting

### "EasyWorship window not found"
- Make sure EasyWorship is open and not minimised to the system tray.
- Check that `EW_WINDOW_TITLE` matches the actual window title text.

### "focus could not be verified, nothing typed"
- This is the safety gate working as intended — it means EasyWorship
  wasn't actually the focused window when the script tried to act, so it
  refused to send any keystrokes. Click on EasyWorship manually first, or
  check whether something else (a notification, another app) is stealing
  focus around the same time.

### Scripture not detected / wrong reference
- Run `python scripture_parser.py` to see the self-test results.
- Speak more slowly and clearly around the book name and numbers.
- Switch `--model small` for better accuracy at the cost of speed.

### High CPU usage
- Tune `SILENCE_THRESHOLD` in `audio_listener.py` for your room.
- Use `--model tiny` for lower CPU load.

### macOS microphone permission denied
- *System Settings → Privacy & Security → Microphone → enable your terminal app.*

### Windows: clicks land in the wrong place
- Re-run `calibrate_click.py` — the window may have moved/resized.
- Run as Administrator if UAC is blocking input injection.

---

## Uninstall / Clean up

```bash
deactivate        # exit venv
rm -rf venv       # delete virtual environment

# Remove cached Whisper model weights
# Windows: %USERPROFILE%\.cache\huggingface\hub\
# macOS/Linux: ~/.cache/huggingface/hub/
```

---

## License

MIT — free to use and modify for ministry and personal use.
