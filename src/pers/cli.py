"""Expose only commands implemented in the current Phase."""

import argparse
import json
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PERS: local environment checks and offline batch collection")
    commands = parser.add_subparsers(dest="command", required=True)
    environment = commands.add_parser("check-environment", help="run synthetic CPU/stack smoke checks")
    environment.add_argument("--output", type=Path, required=True, help="new environment manifest JSON path")
    collection = commands.add_parser("collect", help="bounded Codeforces collection with checkpoint/resume")
    collection.add_argument("--config", type=Path, required=True, help="pilot YAML config")
    args = parser.parse_args(argv)
    if args.command == "collect":
        from pers.ingestion import collect

        try:
            manifest = collect(args.config)
        except (OSError, ValueError, RuntimeError) as error:
            parser.error(str(error))
        print(f"Collection {manifest.status}; requests={manifest.request_count}; "
              f"unique submissions={manifest.unique_submissions}; manifest: {manifest.manifest_path}")
        return 0 if manifest.status == "complete" else 1
    if args.output.exists():
        parser.error(f"output already exists: {args.output}")
    from pers.environment import environment_report

    try:
        report = environment_report(Path(__file__).resolve().parents[2])
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(f"Environment smoke PASS; evidence: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
