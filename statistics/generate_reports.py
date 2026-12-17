#!/usr/bin/env python3
import argparse
import gzip
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STATISTICS_DIR = Path(__file__).resolve().parent
MODEL_IDS_FILE = ROOT / "preparation" / "models.txt"
SUMMARY_SCRIPT = Path(__file__).with_name("summarize_reports.py")
JAR_NAMES = (
    "MetricsRunner.jar",
    "json-20180813.jar",
    "Alloy-6.1.0.jar",
    "slf4j-api-1.7.5.jar",
    "logback-core-1.2.3.jar",
    "logback-classic-1.2.3.jar",
)
METRIC_CLASSES = (
    "pt.haslab.alloy4fun.metrics.MetricHTMLPrinter",
    "pt.haslab.alloy4fun.metrics.MetricTextPrinter",
)
CATALOGS = {
    "metric": "pt.haslab.alloy4fun.metrics.MetricCatalog",
    "reexecution": "pt.haslab.alloy4fun.metrics.ReexecutionCatalog",
}


def decompress(source, destination):
    with gzip.open(source, "rb") as compressed, destination.open("wb") as unpacked:
        shutil.copyfileobj(compressed, unpacked)


def main():
    parser = argparse.ArgumentParser(
        description="Generate Alloy4Fun metric and history statistics."
    )
    parser.add_argument("tag", help="Export suffix, for example 20260728")
    parser.add_argument("export_dir", type=Path, help="Directory containing the .json.gz exports")
    parser.add_argument("metrics_dir", type=Path, help="Directory containing MetricsRunner and dependencies")
    parser.add_argument(
        "--model",
        action="append",
        dest="model_ids",
        help="Process only this model ID; may be supplied more than once",
    )
    parser.add_argument(
        "--catalog",
        choices=CATALOGS,
        default="reexecution",
        help="MetricCatalog (metric) or ReexecutionCatalog (reexecution; default)",
    )
    args = parser.parse_args()

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.tag):
        parser.error("tag may contain only letters, digits, dot, underscore, and hyphen")

    export_dir = args.export_dir.resolve()
    metrics_dir = args.metrics_dir.resolve()
    source_paths = {
        kind: export_dir / f"{kind}_{args.tag}.json.gz"
        for kind in ("models", "links", "instances", "navs")
    }
    missing_sources = [str(path) for path in source_paths.values() if not path.is_file()]
    if missing_sources:
        parser.error(f"missing source export(s): {', '.join(missing_sources)}")

    jar_paths = [metrics_dir / name for name in JAR_NAMES]
    log_config = metrics_dir / "logback.xml"
    missing_dependencies = [str(path) for path in [*jar_paths, log_config] if not path.is_file()]
    if missing_dependencies:
        parser.error(f"missing metrics dependency/dependencies: {', '.join(missing_dependencies)}")

    model_ids = [
        line.strip()
        for line in MODEL_IDS_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    selected_ids = args.model_ids or model_ids
    unknown_ids = [model_id for model_id in selected_ids if model_id not in model_ids]
    if unknown_ids:
        parser.error(f"model ID(s) are not listed in models.txt: {', '.join(unknown_ids)}")

    output_dir = STATISTICS_DIR / "reports" / args.tag
    if args.catalog == "metric":
        output_dir /= "metric-catalog"
    output_dir.mkdir(parents=True, exist_ok=True)
    classpath = os.pathsep.join(str(path) for path in jar_paths)
    catalog_class = CATALOGS[args.catalog]

    with tempfile.TemporaryDirectory(prefix=f".reports-{args.tag}-", dir=ROOT) as temp:
        work_dir = Path(temp)
        input_paths = {}
        for kind, source in source_paths.items():
            destination = work_dir / f"{kind}_{args.tag}.json"
            decompress(source, destination)
            input_paths[kind] = destination

        for model_id in selected_ids:
            for metric_class in METRIC_CLASSES:
                command = [
                    "java",
                    f"-Dlogback.configurationFile={log_config}",
                    "-cp",
                    classpath,
                    metric_class,
                    str(input_paths["models"]),
                    str(input_paths["links"]),
                    str(input_paths["instances"]),
                    str(input_paths["navs"]),
                    model_id,
                    catalog_class,
                ]
                subprocess.run(command, cwd=output_dir, check=True)
            print(f"Generated HTML/text reports for {model_id}")

        summary_command = [
            sys.executable,
            str(SUMMARY_SCRIPT),
            str(source_paths["models"]),
            str(source_paths["instances"]),
            str(output_dir),
            *selected_ids,
        ]
        subprocess.run(summary_command, check=True)


if __name__ == "__main__":
    main()
