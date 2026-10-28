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
    preparation = commands.add_parser("prepare", help="normalize offline observations; not an as-of view")
    preparation.add_argument("--config", type=Path, required=True, help="normalization/evidence YAML config")
    preparation.add_argument("--as-of", action="store_true", help="build cutoff views from an existing normalized snapshot")
    practice = commands.add_parser("audit-practice", help="development-only cutoff candidates and future Practice-label audit")
    practice.add_argument("--config", type=Path, required=True, help="P04 development config")
    pilot = commands.add_parser("pilot", help="offline smoke EDA and pending Gate review packet; no collection")
    pilot.add_argument("--config", type=Path, required=True, help="pilot-analysis YAML config")
    args = parser.parse_args(argv)
    if args.command == "pilot":
        from pers.pilot import analyze_pilot, check_gate, _config
        from pers.datasets import _path
        from pers.contracts import SnapshotManifest

        try:
            config, root = _config(args.config.resolve())
            p04 = json.loads(_path(root, config['p04_manifest']).read_text(encoding='utf-8'))
            normalized = json.loads(_path(root, p04['config']['normalized_manifest']).read_text(encoding='utf-8'))
            report = analyze_pilot(SnapshotManifest.from_dict(normalized['contract']), args.config)
            decision = check_gate(report, args.config)
        except (OSError, ValueError, RuntimeError, KeyError) as error:
            parser.error(str(error))
        print(f"Pilot review: {report.report_path}; Gate {decision.status}; main experiments not authorized")
        return 0
    if args.command == "audit-practice":
        from pers.labels import run_development

        try:
            report = run_development(args.config)
        except (OSError, ValueError, RuntimeError, KeyError) as error:
            parser.error(str(error))
        print(f"Practice audit: {report['run_id']}; users={report['users']}; "
              f"positive pairs={report['positive_pairs']}; research Gate remains PENDING")
        return 0
    if args.command == "prepare":
        if args.as_of:
            from pers.temporal import prepare_as_of

            try:
                view, audit = prepare_as_of(args.config)
            except (OSError, ValueError, RuntimeError, KeyError) as error:
                parser.error(str(error))
            print(f"As-of view: {view.view_id}; audit: {audit.report_path}; research Gate remains PENDING")
            return 0
        from pers.datasets import prepare

        try:
            snapshot = prepare(args.config)
        except (OSError, ValueError, RuntimeError, KeyError) as error:
            parser.error(str(error))
        print(f"Normalized snapshot: {snapshot.snapshot_id}; research Gate remains PENDING")
        return 0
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
