#!/usr/bin/env python3
import argparse
import gzip
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODEL_IDS_FILE = ROOT / "source" / "models.txt"
DEFAULT_EXPORTS_DIR = ROOT / "source" / "gui-exports"
DEFAULT_OUTPUT = ROOT / "source" / "models_gui.jsonl.gz"


def load_model_ids():
    model_ids = [
        line.strip()
        for line in MODEL_IDS_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(model_ids) != len(set(model_ids)):
        raise ValueError(f"Duplicate model IDs in {MODEL_IDS_FILE}")
    return model_ids


def flatten_tree(node, model_id, entry_ids):
    if not isinstance(node, dict):
        raise ValueError(f"Expected an object in the tree for {model_id}")

    entry_id = node.get("_id")
    if not isinstance(entry_id, str):
        raise ValueError(f"Tree entry in {model_id} has no string _id")
    if entry_id in entry_ids:
        raise ValueError(f"Duplicate entry ID in GUI exports: {entry_id}")
    entry_ids.add(entry_id)

    if node.get("original") != model_id:
        raise ValueError(f"Tree entry {entry_id} has unexpected original model ID")
    if not isinstance(node.get("code"), str):
        raise ValueError(f"Tree entry {entry_id} has no string code field")

    children = node.get("children", [])
    if not isinstance(children, list):
        raise ValueError(f"Tree entry {entry_id} has a non-list children field")

    record = {key: value for key, value in node.items() if key not in {"children", "depth"}}
    yield record
    for child in children:
        yield from flatten_tree(child, model_id, entry_ids)


def main():
    parser = argparse.ArgumentParser(
        description="Flatten and merge Alloy4Fun GUI tree exports into gzipped JSON Lines."
    )
    parser.add_argument(
        "exports_dir",
        nargs="?",
        type=Path,
        default=DEFAULT_EXPORTS_DIR,
        help="Directory containing one tree_*.json export per model",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output gzip JSON Lines path",
    )
    args = parser.parse_args()

    exports_dir = args.exports_dir.resolve()
    output = args.output.resolve()
    if not exports_dir.is_dir():
        parser.error(f"GUI exports directory does not exist: {exports_dir}")

    model_ids = load_model_ids()
    expected_ids = set(model_ids)
    export_paths = sorted(exports_dir.glob("*.json"))
    trees_by_model = {}
    for path in export_paths:
        with path.open(encoding="utf-8") as stream:
            tree = json.load(stream)
        if not isinstance(tree, dict):
            raise ValueError(f"GUI export is not a JSON object: {path}")
        model_id = tree.get("original")
        if not isinstance(model_id, str) or model_id not in expected_ids:
            raise ValueError(f"Unexpected model ID {model_id!r} in {path}")
        if tree.get("_id") != model_id:
            raise ValueError(f"Root entry ID does not match model ID in {path}")
        if model_id in trees_by_model:
            raise ValueError(f"Multiple GUI exports found for model {model_id}")
        trees_by_model[model_id] = path

    missing_ids = expected_ids - trees_by_model.keys()
    if missing_ids:
        raise ValueError(f"GUI exports missing for model IDs: {sorted(missing_ids)}")

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_output = output.with_suffix(output.suffix + ".tmp")
    entry_ids = set()
    count = 0
    try:
        with gzip.open(temporary_output, "wt", encoding="utf-8") as merged:
            for model_id in model_ids:
                with trees_by_model[model_id].open(encoding="utf-8") as stream:
                    tree = json.load(stream)
                for record in flatten_tree(tree, model_id, entry_ids):
                    merged.write(json.dumps(record, ensure_ascii=False) + "\n")
                    count += 1
        os.replace(temporary_output, output)
    finally:
        temporary_output.unlink(missing_ok=True)

    print(f"Wrote {count} entries from {len(model_ids)} model exports to {output}")


if __name__ == "__main__":
    main()
