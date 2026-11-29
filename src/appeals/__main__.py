"""Run the app: python -m appeals [--demo] [--port 8000]."""

from __future__ import annotations

import argparse
import os

import uvicorn

from .api import create_app
from .config import Settings


def main() -> None:
    ap = argparse.ArgumentParser(prog="appeals")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--demo", action="store_true", help="Seed synthetic demo users and expose demo logins.")
    args = ap.parse_args()
    if args.demo:
        os.environ["APPEALS_DEMO_MODE"] = "1"
    uvicorn.run(create_app(Settings.from_env()), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
