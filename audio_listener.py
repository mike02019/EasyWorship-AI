"""
audio_listener.py
-----------------
Continuously captures microphone audio and transcribes it locally using
faster-whisper (tiny/base model). Detected scripture references are placed
on a thread-safe queue for the main thread to consume.

Key design choices
------------------
* sounddevice for cross-platform audio capture (callback-based, low latency).
* faster-whisper running on CPU (or CUDA if available) — fully offline.
* Silence threshold gate to skip transcription of ambient noise.
* Non-blocking: the audio callback feeds a raw PCM queue; a worker thread
  drains that queue, accumulates CHUNK_DURATION_SEC of audio, then transcribes.
"""

import logging
import queue
import threading
import time
from typing import Optional

import numpy as np
from scipy.signal import resample_poly
from math import gcd

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Tuneable constants
# ---------------------------------------------------------------------------

MIC_SAMPLE_RATE    = 44_100     # Hz — native microphone rate
WHISPER_SAMPLE_RATE = 16_000    # Hz — what Whisper expects
CHANNELS           = 1
DTYPE              = "float32"

# How many seconds of audio to batch before running Whisper
CHUNK_DURATION_SEC = 4.0

# RMS amplitude below which audio is treated as silence (0.0–1.0 scale)
SILENCE_THRESHOLD = 0.005

# Whisper model to use: "tiny" (~75 MB) or "base" (~145 MB)
# "tiny" is fastest; "base" gives noticeably better accuracy
WHISPER_MODEL      = "base"

# Device to run inference on: "cpu" or "cuda" (auto-detects CUDA if available)
WHISPER_DEVICE     = "auto"

# Beam size for decoding (1 = greedy, fastest; 5 = balanced)
BEAM_SIZE          = 5

# Initial prompt to bias Whisper toward Bible/scripture vocabulary
WHISPER_INITIAL_PROMPT = (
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

# ---------------------------------------------------------------------------
# AudioListener class
# ---------------------------------------------------------------------------

class AudioListener:
    """
    Manages microphone capture, Whisper transcription, and scripture detection.

    Usage
    -----
        from scripture_parser import ScriptureBuffer
        from audio_listener import AudioListener

        buf = ScriptureBuffer()
        listener = AudioListener(scripture_buffer=buf, result_queue=q)
        listener.start()
        # ... main loop reads from q ...
        listener.stop()
    """

    def __init__(
        self,
        scripture_buffer,
        result_queue: queue.Queue,
        device_index: Optional[int] = None,
        model_name: str = WHISPER_MODEL,
        device: str = WHISPER_DEVICE,
    ):
        """
        Parameters
        ----------
        scripture_buffer : ScriptureBuffer
            Rolling text buffer that detects and deduplicates references.
        result_queue : queue.Queue
            Parsed scripture strings are placed here for the main thread.
        device_index : int or None
            sounddevice input device index. None = system default.
        model_name : str
            Whisper model size ("tiny", "base", "small", …).
        device : str
            "cpu", "cuda", or "auto".
        """
        self.scripture_buffer = scripture_buffer
        self.result_queue = result_queue
        self.device_index = device_index
        self.model_name = model_name
        self.device = device

        self._raw_audio_queue: queue.Queue = queue.Queue()
        self._stop_event = threading.Event()
        self._paused = threading.Event()  # Set = paused, Clear = running
        self._model = None

        self._capture_thread: Optional[threading.Thread] = None
        self._transcribe_thread: Optional[threading.Thread] = None

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def start(self):
        """Load the Whisper model and begin listening."""
        self._load_model()
        self._stop_event.clear()
        self._paused.clear()

        self._capture_thread = threading.Thread(
            target=self._capture_loop, name="audio-capture", daemon=True
        )
        self._transcribe_thread = threading.Thread(
            target=self._transcribe_loop, name="stt-worker", daemon=True
        )
        self._capture_thread.start()
        self._transcribe_thread.start()
        logger.info("AudioListener started.")

    def stop(self):
        """Signal threads to stop and wait for them to finish."""
        self._stop_event.set()
        if self._capture_thread:
            self._capture_thread.join(timeout=3)
        if self._transcribe_thread:
            self._transcribe_thread.join(timeout=3)
        logger.info("AudioListener stopped.")

    def pause(self):
        """Temporarily suspend transcription (used during GUI automation)."""
        self._paused.set()

    def resume(self):
        """Resume transcription after a pause."""
        self._paused.clear()
        # Flush stale audio accumulated while paused
        while not self._raw_audio_queue.empty():
            try:
                self._raw_audio_queue.get_nowait()
            except queue.Empty:
                break
        self.scripture_buffer.clear()

    # ------------------------------------------------------------------
    # Internal: model loading
    # ------------------------------------------------------------------

    def _load_model(self):
        logger.info("Loading faster-whisper model '%s' …", self.model_name)
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "faster-whisper is not installed. "
                "Run: pip install faster-whisper"
            ) from exc

        device = self.device
        if device == "auto":
            try:
                import torch
                device = "cuda" if torch.cuda.is_available() else "cpu"
            except ImportError:
                device = "cpu"

        compute_type = "float16" if device == "cuda" else "int8"
        self._model = WhisperModel(
            self.model_name,
            device=device,
            compute_type=compute_type,
        )
        logger.info(
            "faster-whisper model loaded on %s (compute_type=%s).",
            device, compute_type
        )

    # ------------------------------------------------------------------
    # Internal: audio capture loop (runs in _capture_thread)
    # ------------------------------------------------------------------

    def _capture_loop(self):
        """Opens the sounddevice stream and feeds raw PCM into the queue."""
        try:
            import sounddevice as sd
        except ImportError as exc:
            raise RuntimeError(
                "sounddevice is not installed. Run: pip install sounddevice"
            ) from exc

        frames_per_chunk = int(MIC_SAMPLE_RATE * 0.1)  # 100 ms blocks

        def _callback(indata, frames, time_info, status):
            if status:
                logger.debug("sounddevice status: %s", status)
            if not self._paused.is_set():
                # Put a copy so the callback buffer can be reused
                self._raw_audio_queue.put(indata[:, 0].copy())

        with sd.InputStream(
            samplerate=MIC_SAMPLE_RATE,
            channels=CHANNELS,
            dtype=DTYPE,
            device=self.device_index,
            blocksize=frames_per_chunk,
            callback=_callback,
        ):
            logger.info(
                "Microphone stream open (device=%s, %d Hz).",
                self.device_index, MIC_SAMPLE_RATE
            )
            while not self._stop_event.is_set():
                time.sleep(0.05)

    # ------------------------------------------------------------------
    # Internal: transcription loop (runs in _transcribe_thread)
    # ------------------------------------------------------------------

    def _resample(self, audio: np.ndarray) -> np.ndarray:
        """Resample audio from MIC_SAMPLE_RATE to WHISPER_SAMPLE_RATE (16 kHz)."""
        if MIC_SAMPLE_RATE == WHISPER_SAMPLE_RATE:
            return audio
        # Use rational resampling: 16000/44100 = 160/441
        divisor = gcd(WHISPER_SAMPLE_RATE, MIC_SAMPLE_RATE)
        up = WHISPER_SAMPLE_RATE // divisor    # 160
        down = MIC_SAMPLE_RATE // divisor      # 441
        return resample_poly(audio, up, down).astype(np.float32)

    def _transcribe_loop(self):
        """
        Accumulates audio chunks, gates on silence, runs Whisper, then
        checks the output for scripture references.
        """
        # Chunk size in microphone samples (at MIC_SAMPLE_RATE)
        chunk_samples = int(MIC_SAMPLE_RATE * CHUNK_DURATION_SEC)
        buffer = np.zeros(0, dtype=np.float32)

        while not self._stop_event.is_set():
            # Drain raw queue into our accumulation buffer
            try:
                while True:
                    frame = self._raw_audio_queue.get(timeout=0.05)
                    buffer = np.concatenate([buffer, frame])
            except queue.Empty:
                pass

            if len(buffer) < chunk_samples:
                continue  # Not enough audio yet

            # Take exactly chunk_samples worth
            audio_chunk = buffer[:chunk_samples]
            buffer = buffer[chunk_samples:]

            # --- Silence gate ---
            rms = float(np.sqrt(np.mean(audio_chunk ** 2)))
            if rms < SILENCE_THRESHOLD:
                logger.debug("Silence detected (RMS=%.4f) — skipping.", rms)
                continue

            # --- Resample 44.1 kHz → 16 kHz for Whisper ---
            audio_16k = self._resample(audio_chunk)
            logger.debug(
                "Audio chunk: %.1fs @ %d Hz → %d samples @ %d Hz (RMS=%.4f)",
                len(audio_chunk) / MIC_SAMPLE_RATE,
                MIC_SAMPLE_RATE,
                len(audio_16k),
                WHISPER_SAMPLE_RATE,
                rms,
            )

            # --- Transcribe ---
            t0 = time.monotonic()
            try:
                segments, _info = self._model.transcribe(
                    audio_16k,
                    beam_size=BEAM_SIZE,
                    language="en",
                    vad_filter=True,
                    vad_parameters=dict(
                        min_silence_duration_ms=500,
                        speech_pad_ms=300,
                    ),
                    initial_prompt=WHISPER_INITIAL_PROMPT,
                )
                text = " ".join(seg.text for seg in segments).strip()
            except Exception as e:
                logger.error("Whisper transcription error: %s", e)
                continue

            elapsed_ms = (time.monotonic() - t0) * 1000
            if text:
                logger.debug("STT [%.0f ms]: %s", elapsed_ms, text)

                # --- Scripture detection ---
                scripture = self.scripture_buffer.feed(text)
                if scripture:
                    logger.info("✅ Scripture detected: %s", scripture)
                    self.result_queue.put(scripture)
                else:
                    logger.debug("No scripture match in: '%s'", text)


# ---------------------------------------------------------------------------
# Utility: list available audio devices
# ---------------------------------------------------------------------------

def list_audio_devices():
    """Print all available audio input devices with their indices."""
    try:
        import sounddevice as sd
        devices = sd.query_devices()
        print("\nAvailable audio input devices:")
        print("-" * 60)
        for i, d in enumerate(devices):
            if d["max_input_channels"] > 0:
                print(f"  [{i:2d}] {d['name']}  ({int(d['default_samplerate'])} Hz)")
        print()
    except ImportError:
        print("sounddevice not installed.")


# ---------------------------------------------------------------------------
# Stand-alone test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import queue as q_mod

    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    list_audio_devices()

    from scripture_parser import ScriptureBuffer

    result_q: queue.Queue = q_mod.Queue()
    buf = ScriptureBuffer()
    listener = AudioListener(scripture_buffer=buf, result_queue=result_q)

    print("Listening… speak a Bible reference. Press Ctrl+C to stop.\n")
    listener.start()
    try:
        while True:
            try:
                ref = result_q.get(timeout=0.5)
                print(f"\n>>> Detected: {ref}\n")
            except q_mod.Empty:
                pass
    except KeyboardInterrupt:
        print("\nStopping…")
        listener.stop()