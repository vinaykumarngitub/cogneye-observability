from __future__ import annotations

from urllib import request
from .api import run_server
from .storage import TelemetryStore
import argparse
import json
import os
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cogneye", description="CognEye agent observability")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="Run the local ingestion API and dashboard")
    serve.add_argument("--host", default=os.getenv("COGNEYE_HOST", "127.0.0.1"))
    serve.add_argument("--port", type=int, default=int(os.getenv("COGNEYE_PORT", "8080")))
    serve.add_argument("--db", default=os.getenv("COGNEYE_DB", ".cogneye/cogneye.db"))

    init_db = sub.add_parser("init-db", help="Create or migrate the local database")
    init_db.add_argument("--db", default=os.getenv("COGNEYE_DB", ".cogneye/cogneye.db"))

    summary = sub.add_parser("summary", help="Print a JSON summary from the local database")
    summary.add_argument("--db", default=os.getenv("COGNEYE_DB", ".cogneye/cogneye.db"))
    summary.add_argument("--project-id")

    health = sub.add_parser("healthcheck", help="Call the health endpoint")
    health.add_argument("--url", default="http://127.0.0.1:8080/health")

    args = parser.parse_args(argv)

    if args.command == "serve":
        run_server(host=args.host, port=args.port, db_path=args.db)
        return 0
    if args.command == "init-db":
        TelemetryStore(args.db)
        print(f"Initialized {args.db}")
        return 0
    if args.command == "summary":
        print(json.dumps(TelemetryStore(args.db).summary(project_id=args.project_id), indent=2))
        return 0
    if args.command == "healthcheck":
        with request.urlopen(args.url, timeout=3) as response:
            if response.status != 200:
                return 1
            print(response.read().decode("utf-8"))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())

