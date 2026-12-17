#!/usr/bin/env python3
import argparse
import gzip
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


PREPARATION_DIR = Path(__file__).resolve().parent
ROOT = PREPARATION_DIR.parent
IDS_FILE = ROOT / "source" / "models.txt"
COMMENT_SCRIPT = PREPARATION_DIR / "remove_comments.py"
OUTPUT_DIR = ROOT / "dataset-release" / "entries"


def load_model_ids():
    return [
        line.strip()
        for line in IDS_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def extract_bases(source, model_ids, bases_path):
    remaining = set(model_ids)
    with gzip.open(source, "rt", encoding="utf-8") as entries, bases_path.open(
        "w", encoding="utf-8"
    ) as bases:
        for line in entries:
            record = json.loads(line)
            model_id = record.get("_id")
            if model_id in remaining:
                bases.write(line)
                remaining.remove(model_id)
    if remaining:
        raise ValueError(f"Base entries missing from source export: {sorted(remaining)}")


def validate_jsonl_gzip(path, expected_count):
    count = 0
    with gzip.open(path, "rt", encoding="utf-8") as entries:
        for line in entries:
            json.loads(line)
            count += 1
    if count != expected_count:
        raise ValueError(f"{path.name}: expected {expected_count} entries, found {count}")


def process_model(source, model_id, work_dir):
    raw_path = work_dir / f"{model_id}.json"
    output_path = OUTPUT_DIR / f"{model_id}.jsonl.gz"
    count = 0
    with gzip.open(source, "rt", encoding="utf-8") as entries, raw_path.open(
        "w", encoding="utf-8"
    ) as extracted:
        for line in entries:
            record = json.loads(line)
            if record.get("original") == model_id:
                extracted.write(line)
                count += 1
    if count == 0:
        raise ValueError(f"No entries found for {model_id}")

    temporary_output = output_path.with_suffix(output_path.suffix + ".tmp")
    try:
        with gzip.open(temporary_output, "wb") as anonymized:
            process = subprocess.Popen(
                [sys.executable, str(COMMENT_SCRIPT), model_id],
                cwd=work_dir,
                stdout=subprocess.PIPE,
            )
            if process.stdout is None:
                raise RuntimeError("Could not read anonymizer output")
            with process.stdout:
                shutil.copyfileobj(process.stdout, anonymized)
            return_code = process.wait()
            if return_code != 0:
                raise subprocess.CalledProcessError(return_code, process.args)
        validate_jsonl_gzip(temporary_output, count)
        os.replace(temporary_output, output_path)
    finally:
        raw_path.unlink(missing_ok=True)
        temporary_output.unlink(missing_ok=True)
    return count


def main():
    parser = argparse.ArgumentParser(
        description="Extract selected Alloy4Fun entries and remove user-added code comments."
    )
    parser.add_argument("models_json_gz", type=Path, help="gzip-compressed JSON Lines model export")
    args = parser.parse_args()
    source = args.models_json_gz.resolve()
    if not source.is_file():
        parser.error(f"model export does not exist: {source}")

    model_ids = load_model_ids()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=".prepare-entries-", dir=ROOT) as temporary:
        work_dir = Path(temporary)
        extract_bases(source, model_ids, work_dir / "bases.json")
        counts = {}
        for model_id in model_ids:
            counts[model_id] = process_model(source, model_id, work_dir)
            print(f"{model_id}\t{counts[model_id]}")

    print(f"TOTAL\t{sum(counts.values())}")


if __name__ == "__main__":
    main()
