"""Police Chief bot — start here.

    python main.py                 start the engine + dashboard (http://<pc-ip>:8765)
    python main.py --check         test phone, OCR and DeepSeek, then exit
    python main.py --ask "go confiscate a level 4 ammo"   one request from the terminal
"""
from __future__ import annotations

import argparse
import logging
import sys
import time

from bot import LOG_DIR


def setup_logging() -> None:
    LOG_DIR.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout),
                  logging.FileHandler(LOG_DIR / "bot.log", encoding="utf-8")],
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Police Chief automation bot")
    ap.add_argument("--check", action="store_true", help="run the doctor and exit")
    ap.add_argument("--ask", metavar="TEXT", help="send one request and print what happens")
    ap.add_argument("--no-dashboard", action="store_true", help="run the engine without the web page")
    args = ap.parse_args()
    setup_logging()

    if args.check:
        from tools.doctor import run
        sys.exit(run())

    from bot.engine import Engine
    engine = Engine()
    engine.start()

    if args.ask:
        engine.submit_request(args.ask)
        time.sleep(1)
        deadline = time.time() + 90
        while time.time() < deadline and (not engine.commands.empty() or len(engine.events) < 3):
            time.sleep(1)
        time.sleep(3)
        for e in engine.events:
            print(f"{e['t']} [{e['kind']}] {e['text']}")
        return

    if args.no_dashboard:
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            engine.stop()
        return

    from dashboard.server import serve
    print(f"\n  Precinct Control → http://localhost:{engine.settings['dashboard']['port']}\n"
          f"  Mode: {'DRY-RUN (no taps)' if engine.dry_run else 'LIVE'} · Autopilot: {engine.mode}\n"
          f"  Stop at any time: Ctrl+C, or create a file named STOP in this folder.\n")
    try:
        serve(engine, engine.settings)
    finally:
        engine.stop()


if __name__ == "__main__":
    main()
