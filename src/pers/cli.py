"""Expose only commands implemented in the current Phase."""

import argparse
import json
from pathlib import Path
import sys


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
    freezing = commands.add_parser("freeze-data", help="pin reviewed dataset/protocol metadata; never grant Gate approval")
    freezing.add_argument("--config", type=Path, required=True, help="approved locked protocol YAML")
    freezing.add_argument("--inputs", type=Path, help="versioned freeze inputs YAML with pinned checksums")
    run_inputs = commands.add_parser("check-run-inputs", help="check reviewed Validation features only; no models or labels")
    run_inputs.add_argument("--config", type=Path, required=True, help="strict Validation run YAML")
    validation = commands.add_parser("validate", help="Validation-only model run and manifest; no Test labels",
                                     description="Validation only; no Test labels.")
    validation.add_argument("--config", type=Path, required=True, help="experiments YAML pinning the Validation run and model configs")
    packaging = commands.add_parser("package-demo", help="package the prepared local demo bundle; no training or network")
    packaging.add_argument("--config", type=Path, required=True, help="demo bundle YAML config")
    serving = commands.add_parser("serve-demo", help="serve a prepared demo bundle on localhost; no training or network")
    serving.add_argument("--bundle", type=Path, required=True, help="prepared demo bundle directory")
    serving.add_argument("--static", type=Path, help="built frontend directory (default: frontend/dist when it exists)")
    serving.add_argument("--port", type=int, default=8000, help="localhost port (default 8000)")
    args = parser.parse_args(argv)
    from pers.core.paths import is_archived_config
    for path in (getattr(args, 'config', None), getattr(args, 'inputs', None)):
        if path is not None and is_archived_config(path):
            parser.error('archived configs are read-only; restore inputs and prepare a reviewed current config first')
    if args.command == "package-demo":
        from pers.demo.bundle import package_demo

        try:
            manifest = package_demo(args.config)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
            parser.error(str(error))
        print(f"Demo bundle manifest: {manifest}")
        return 0
    if args.command == "serve-demo":
        if not 1 <= args.port <= 65535:
            parser.error("--port must be between 1 and 65535")
        if args.static is not None and not args.static.is_dir():
            parser.error(f"--static is not a directory: {args.static}")
        import uvicorn
        from pers.demo.api import create_app

        static = args.static
        if static is None and (default := Path(__file__).resolve().parents[2] / "frontend" / "dist").is_dir():
            static = default
        app = create_app(args.bundle, static)
        if app.state.bundle_error:
            print(f"Bundle unavailable, /api returns 503: {app.state.bundle_error}", file=sys.stderr)
        uvicorn.run(app, host="127.0.0.1", port=args.port)
        return 0
    if args.command == "check-run-inputs":
        from pers.data.run_inputs import load_validation_features

        try:
            context = load_validation_features(args.config)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
            parser.error(str(error))
        print(f"Validation feature context: {context.context_id}; users={len(context.user_ids)}; no models or labels loaded")
        return 0
    if args.command == "validate":
        from pers.experiments.temporal.runner import run_validation

        try:
            manifest = run_validation(args.config)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
            parser.error(str(error))
        print(f"Validation run manifest: {manifest}; Validation only; no Test labels")
        return 0
    if args.command == "freeze-data":
        from pers.data.freeze import freeze_from_config

        try:
            snapshot = freeze_from_config(args.config, args.inputs)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
            parser.error(str(error))
        print(f"Frozen dataset/protocol: {snapshot.manifest_id}; snapshot: {snapshot.snapshot_id}")
        return 0
    if args.command == "pilot":
        from pers.evaluation.pilot import analyze_pilot, check_gate, _config
        from pers.data.datasets import _path
        from pers.core.contracts import SnapshotManifest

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
        from pers.evaluation.labels import run_development

        try:
            report = run_development(args.config)
        except (OSError, ValueError, RuntimeError, KeyError) as error:
            parser.error(str(error))
        print(f"Practice audit: {report['run_id']}; users={report['users']}; "
              f"positive pairs={report['positive_pairs']}; research Gate remains PENDING")
        return 0
    if args.command == "prepare":
        if args.as_of:
            from pers.data.temporal import prepare_as_of

            try:
                view, audit = prepare_as_of(args.config)
            except (OSError, ValueError, RuntimeError, KeyError) as error:
                parser.error(str(error))
            print(f"As-of view: {view.view_id}; audit: {audit.report_path}; research Gate remains PENDING")
            return 0
        from pers.data.datasets import prepare

        try:
            snapshot = prepare(args.config)
        except (OSError, ValueError, RuntimeError, KeyError) as error:
            parser.error(str(error))
        print(f"Normalized snapshot: {snapshot.snapshot_id}; research Gate remains PENDING")
        return 0
    if args.command == "collect":
        from pers.data.ingestion import collect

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
