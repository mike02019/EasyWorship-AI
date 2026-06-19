"""
diagnose.py
-----------
Quick diagnostic to test each stage of the pipeline independently.

Usage:
    python diagnose.py --device 5

It will:
  1. Record 6 seconds of audio from your mic
  2. Show audio levels (RMS) so you can verify the mic is working
  3. Resample 44.1kHz -> 16kHz
  4. Run Whisper transcription
  5. Run the scripture parser on the result
  6. Also test the scripture parser with known inputs
"""

import argparse
import sys
import time
import numpy as np

def main():
    parser = argparse.ArgumentParser(description="Diagnose EasyWorship pipeline")
    parser.add_argument("--device", type=int, default=None, help="Audio device index")
    parser.add_argument("--model", default="base", help="Whisper model size")
    args = parser.parse_args()

    print("=" * 60)
    print("  EasyWorship Diagnostic Tool")
    print("=" * 60)

    # ---- Step 0: Test scripture parser with known inputs ----
    print("\n--- STEP 0: Scripture Parser Test (known inputs) ---")
    from scripture_parser import parse_scripture

    test_inputs = [
        "John chapter three verse sixteen",
        "John 3 16",
        "Romans chapter eight verse twenty eight",
        "Genesis chapter one verse one",
        "Psalm 23 verse 1",
        "first corinthians chapter thirteen verse one",
        "Revelation twenty two verse twenty one",
    ]

    for inp in test_inputs:
        result = parse_scripture(inp)
        status = "✅" if result else "❌"
        print(f"  {status} '{inp}' -> {result}")

    # ---- Step 1: Record audio ----
    print(f"\n--- STEP 1: Recording 6 seconds of audio (device={args.device}) ---")
    print("    >> SPEAK A BIBLE REFERENCE NOW (e.g. 'John chapter 3 verse 16') <<\n")

    try:
        import sounddevice as sd
    except ImportError:
        print("ERROR: sounddevice not installed")
        sys.exit(1)

    MIC_RATE = 44100
    DURATION = 6  # seconds
    
    try:
        audio = sd.rec(
            int(MIC_RATE * DURATION),
            samplerate=MIC_RATE,
            channels=1,
            dtype="float32",
            device=args.device,
        )
        # Show countdown
        for i in range(DURATION, 0, -1):
            print(f"    Recording... {i}s remaining", end="\r")
            time.sleep(1)
        sd.wait()
        print("    Recording complete!              ")
    except Exception as e:
        print(f"ERROR recording: {e}")
        sys.exit(1)

    audio = audio.flatten()

    # ---- Step 2: Check audio levels ----
    print("\n--- STEP 2: Audio Level Analysis ---")
    rms = float(np.sqrt(np.mean(audio ** 2)))
    peak = float(np.max(np.abs(audio)))
    print(f"  RMS level:  {rms:.6f}")
    print(f"  Peak level: {peak:.6f}")

    if rms < 0.001:
        print("  ⚠️  WARNING: Audio level is VERY LOW. Your mic may not be working!")
        print("       Try a different --device or check mic permissions.")
    elif rms < 0.005:
        print("  ⚠️  WARNING: Audio level is low. Speech may be too quiet.")
    else:
        print("  ✅ Audio levels look OK.")

    # ---- Step 3: Resample ----
    print("\n--- STEP 3: Resampling 44.1kHz -> 16kHz ---")
    from scipy.signal import resample_poly
    from math import gcd

    WHISPER_RATE = 16000
    divisor = gcd(WHISPER_RATE, MIC_RATE)
    up = WHISPER_RATE // divisor
    down = MIC_RATE // divisor
    audio_16k = resample_poly(audio, up, down).astype(np.float32)
    print(f"  Input:  {len(audio)} samples @ {MIC_RATE} Hz = {len(audio)/MIC_RATE:.1f}s")
    print(f"  Output: {len(audio_16k)} samples @ {WHISPER_RATE} Hz = {len(audio_16k)/WHISPER_RATE:.1f}s")
    print(f"  ✅ Resampling complete.")

    # ---- Step 4: Whisper transcription ----
    print(f"\n--- STEP 4: Whisper Transcription (model={args.model}) ---")
    from faster_whisper import WhisperModel

    INITIAL_PROMPT = (
        "Genesis, Exodus, Leviticus, Numbers, Deuteronomy, Joshua, Judges, Ruth, "
        "Samuel, Kings, Chronicles, Ezra, Nehemiah, Esther, Job, Psalms, Psalm, "
        "Proverbs, Ecclesiastes, Song of Solomon, Isaiah, Jeremiah, Lamentations, "
        "Ezekiel, Daniel, Hosea, Joel, Amos, Obadiah, Jonah, Micah, Nahum, "
        "Habakkuk, Zephaniah, Haggai, Zechariah, Malachi, Matthew, Mark, Luke, "
        "John, Acts, Romans, Corinthians, Galatians, Ephesians, Philippians, "
        "Colossians, Thessalonians, Timothy, Titus, Philemon, Hebrews, James, "
        "Peter, Jude, Revelation. "
        "Chapter one, verse sixteen. Chapter three, verse five. "
        "First, Second, Third. Bible scripture reference."
    )

    print("  Loading model...")
    model = WhisperModel(args.model, device="cpu", compute_type="int8")

    print("  Transcribing...")
    t0 = time.monotonic()

    # Try with different settings
    configs = [
        ("With VAD + prompt", dict(beam_size=5, language="en", vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500, speech_pad_ms=300),
            initial_prompt=INITIAL_PROMPT)),
        ("Without VAD, with prompt", dict(beam_size=5, language="en", vad_filter=False,
            initial_prompt=INITIAL_PROMPT)),
        ("Without VAD, no prompt", dict(beam_size=5, language="en", vad_filter=False)),
        ("Greedy, no prompt", dict(beam_size=1, language="en", vad_filter=False)),
    ]

    for config_name, config_params in configs:
        try:
            segments, info = model.transcribe(audio_16k, **config_params)
            text = " ".join(seg.text for seg in segments).strip()
            elapsed = (time.monotonic() - t0) * 1000
            print(f"\n  [{config_name}]")
            print(f"    Detected language: {info.language} (prob={info.language_probability:.2f})")
            print(f"    Duration: {info.duration:.1f}s")
            print(f"    Transcription: \"{text}\"")

            # ---- Step 5: Scripture parsing ----
            result = parse_scripture(text)
            if result:
                print(f"    ✅ Scripture parsed: {result}")
            else:
                print(f"    ❌ No scripture reference found in transcription")
        except Exception as e:
            print(f"    ERROR: {e}")

        t0 = time.monotonic()

    print("\n" + "=" * 60)
    print("  Diagnostic complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
