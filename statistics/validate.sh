#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
PROJECT_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
LIB_DIR="$SCRIPT_DIR/lib"
MODEL_IDS="$PROJECT_DIR/source/models.txt"
OUTPUT_DIR="$SCRIPT_DIR/validation"

if [ "$#" -gt 1 ]; then
  echo "Usage: $0 [MODEL_ID]" >&2
  exit 2
fi

for dependency in \
  "$LIB_DIR/MetricsRunner.jar" \
  "$LIB_DIR/json-20180813.jar" \
  "$LIB_DIR/Alloy-6.1.0.jar" \
  "$LIB_DIR/slf4j-api-1.7.5.jar" \
  "$LIB_DIR/logback-core-1.2.3.jar" \
  "$LIB_DIR/logback-classic-1.2.3.jar" \
  "$LIB_DIR/logback.xml"
do
  if [ ! -f "$dependency" ]; then
    echo "Missing validation dependency: $dependency" >&2
    exit 1
  fi
done

CLASSPATH="$LIB_DIR/MetricsRunner.jar:$LIB_DIR/json-20180813.jar:$LIB_DIR/Alloy-6.1.0.jar:$LIB_DIR/slf4j-api-1.7.5.jar:$LIB_DIR/logback-core-1.2.3.jar:$LIB_DIR/logback-classic-1.2.3.jar"
mkdir -p "$OUTPUT_DIR"
TEMP_FILE=""

cleanup_temp_file() {
  if [ -n "$TEMP_FILE" ]; then
    rm -f "$TEMP_FILE"
  fi
}

trap cleanup_temp_file EXIT

validate_model() {
  local model_id="$1"
  local source="$PROJECT_DIR/dataset-release/entries/${model_id}.jsonl.gz"

  if [[ ! "$model_id" =~ ^[[:alnum:]_-]+$ ]] || ! awk -v id="$model_id" '$1 == id { found = 1 } END { exit !found }' "$MODEL_IDS"; then
    echo "Unknown model ID: $model_id" >&2
    return 1
  fi
  if [ ! -f "$source" ]; then
    echo "Missing anonymized entries: $source" >&2
    return 1
  fi

  TEMP_FILE="$(mktemp "${TMPDIR:-/tmp}/alloy4fun-validate.XXXXXX")"
  gzip -cd "$source" > "$TEMP_FILE"

  echo "Validating $model_id"
  (
    cd "$OUTPUT_DIR"
    java "-Dlogback.configurationFile=$LIB_DIR/logback.xml" \
      -cp "$CLASSPATH" \
      pt.haslab.alloy4fun.metrics.MetricHTMLPrinter \
    "$TEMP_FILE" "$model_id" pt.haslab.alloy4fun.metrics.ReexecutionCatalog
  )

  rm -f "$TEMP_FILE"
  TEMP_FILE=""
}

if [ "$#" -eq 1 ]; then
  validate_model "$1"
else
  while IFS= read -r model_id _; do
    [ -n "$model_id" ] || continue
    validate_model "$model_id"
  done < "$MODEL_IDS"
fi
