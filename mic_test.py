"""
mic_test.py
-----------
Standalone diagnostic to verify the microphone is actually capturing audio.
Run this BEFORE running main.py to confirm your device index and levels work.

Usage:
    python mic_test.py --device 12
"""

import argparse
import time
import numpy as np
import sounddevice as sd

parser = argparse.ArgumentParser()
parser.add_argument("--device", type=int, default=None, help="Audio device index")
parser.add_argument("--samplerate", type=int, default=44100, help="Sample rate")
args = parser.parse_args()

print(f"\nTesting device index: {args.device}")
print(f"Sample rate: {args.samplerate} Hz")
print("Speak NOW. Watch the bar below — it should move when you talk.")
print("Press Ctrl+C to stop.\n")

def callback(indata, frames, time_info, status):
    if status:
        print(f"Status: {status}")
    volume_norm = np.linalg.norm(indata) * 10
    bar = "#" * int(volume_norm)
    rms = np.sqrt(np.mean(indata**2))
    print(f"\rRMS: {rms:.6f}  |  {bar:<50}", end="", flush=True)

try:
    with sd.InputStream(
        device=args.device,
        channels=1,
        samplerate=args.samplerate,
        callback=callback,
        blocksize=2048,
    ):
        while True:
            time.sleep(0.1)
except KeyboardInterrupt:
    print("\n\nStopped.")
except Exception as e:
    print(f"\n\nERROR: {e}")