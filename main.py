"""
main.py
-------
Entry point for the EasyWorship Scripture Automation system.

Run with:
    python main.py

Optional flags:
    --device   INT     Audio input device index (default: system default)
    --model    STR     Whisper model size: tiny | base | small  (default: base)
    --list-devices     Print available audio input devices and exit
    --dry-run          Parse and print references but do NOT send to EasyWorship
    --log-level STR    Logging verbosity: DEBUG | INFO | WARNING  (default: INFO)
"""

import argparse
import logging
import queue
import signal
import sys
import time

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Real-time Bible scripture detection → EasyWorship automation",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument(
        "--device", type=int, default=None,
        help="Audio input device index (run --list-devices to see options)",
    )
    p.add_argument(
        "--model", choices=["tiny", "base", "small", "medium"], default="base",
        help="Whisper model size. 'tiny' is fastest; 'base' is recommended.",
    )
    p.add_argument(
        "--list-devices", action="store_true",
        help="Print available audio input devices and exit.",
    )
    p.add_argument(
        "--dry-run", action="store_true",
        help="Detect and print scriptures without sending to EasyWorship.",
    )
    p.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Console logging verbosity.",
    )
    return p


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------

def main():
    args = build_arg_parser().parse_args()

    # Configure logging
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    logger = logging.getLogger("main")

    # ------------------------------------------------------------------
    # Optional: list audio devices
    # ------------------------------------------------------------------
    if args.list_devices:
        from audio_listener import list_audio_devices
        list_audio_devices()
        sys.exit(0)

    # ------------------------------------------------------------------
    # Imports (deferred so --list-devices works without all deps)
    # ------------------------------------------------------------------
    from scripture_parser import ScriptureBuffer
    from audio_listener import AudioListener
    if not args.dry_run:
        from easyworship_control import send_to_easyworship

    # ------------------------------------------------------------------
    # Component wiring
    # ------------------------------------------------------------------
    result_queue: queue.Queue = queue.Queue()
    scripture_buffer = ScriptureBuffer(max_words=50, cooldown_seconds=6.0)

    listener = AudioListener(
        scripture_buffer=scripture_buffer,
        result_queue=result_queue,
        device_index=args.device,
        model_name=args.model,
    )

    # ------------------------------------------------------------------
    # Graceful shutdown on Ctrl+C or SIGTERM
    # ------------------------------------------------------------------
    _running = True

    def _shutdown(sig, frame):
        nonlocal _running
        logger.info("Shutdown signal received — stopping.")
        _running = False

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    # ------------------------------------------------------------------
    # Start listening
    # ------------------------------------------------------------------
    print("\n" + "=" * 60)
    print("  EasyWorship Scripture Automation — RUNNING")
    print(f"  Model : {args.model}")
    print(f"  Device: {args.device if args.device is not None else 'system default'}")
    print(f"  Mode  : {'DRY RUN (console only)' if args.dry_run else 'LIVE → EasyWorship'}")
    print("  Press Ctrl+C to stop.")
    print("=" * 60 + "\n")

    listener.start()

    # ------------------------------------------------------------------
    # Main loop: drain result queue and drive GUI automation
    # ------------------------------------------------------------------
    while _running:
        try:
            scripture = result_queue.get(timeout=0.2)
        except queue.Empty:
            continue

        print(f"\n[SCRIPTURE DETECTED] {scripture}")

        if args.dry_run:
            print(f"     [DRY RUN] Would send: {scripture}")
        else:
            # Pause mic before GUI interaction to avoid echo/loop trigger
            listener.pause()
            try:
                success = send_to_easyworship(scripture)
                if success:
                    print(f"     [LIVE SENT] Sent to EasyWorship.")
                else:
                    print(f"     [WARNING] EasyWorship not reachable — printed to console.")
            finally:
                # Always resume, even if EW automation failed
                time.sleep(0.5)
                listener.resume()

    # ------------------------------------------------------------------
    # Clean up
    # ------------------------------------------------------------------
    listener.stop()
    print("\nGoodbye.")


if __name__ == "__main__":
    main()