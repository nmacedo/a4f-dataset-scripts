# Internal workflow

This file documents how the release files are prepared and how to generate statistics reports. It is not part of the Zenodo release.

## Project layout

- `source/`: original compressed exports; not for release.
- `release/`: release README and anonymized compressed entries. Upload only this folder's contents to Zenodo, retaining the `entries/` directory.
- `preparation/`: model IDs and scripts used to prepare the release.
- `statistics/`: statistics and validation scripts, dependencies, and generated reports; not for release.

## Release data preparation

The source model export is gzip-compressed JSON Lines. `preparation/models.txt` lists the 21 model IDs, and `preparation/remove_comments.py` removes code comments that are not found in the baseline model.

From the project root, run:

```sh
python3 preparation/prepare_entries.py source/models_20260728.json.gz
```

`prepare_entries.py` extracts the baseline records into a temporary `bases.json`, extracts all records matching each `original` ID, runs `remove_comments.py`, validates the resulting JSON Lines and entry counts, and writes compressed files to `release/entries/`. Baselines and raw per-model extracts are temporary and removed after processing. It uses only Python's standard library.

`release/README.md` is the release-facing description. Course editions and enrollment estimates in its table are from the previous description; the model export does not associate individual entries with a course, so confirm any 2025/26 course attributions before depositing.

## Statistics reports

The legacy `process.sh` also generated HTML and text metrics reports with Alloy4Fun's `MetricsRunner`, and per-model execution-history summaries. These reports are not part of the Zenodo release.

The report generator uses the four compressed source files (`models`, `links`, `instances`, and `navs`) in `source/` and the metrics dependencies in `statistics/lib/`. From the project root, for example:

```sh
python3 statistics/generate_reports.py 20260728 \
  source \
  statistics/lib
```

By default, it processes all IDs in `preparation/models.txt`. To test one model first, add `--model MODEL_ID`:

```sh
python3 statistics/generate_reports.py 20260728 \
  source \
  statistics/lib \
  --model WGdhwKZnCu7aKhXq9
```

The default catalog is `ReexecutionCatalog`, preserving the existing behavior. To use the non-reexecution `MetricCatalog`, add `--catalog metric`; this is expected to run faster. For example:

```sh
python3 statistics/generate_reports.py 20260728 \
  source \
  statistics/lib \
  --catalog metric \
  --model WGdhwKZnCu7aKhXq9
```

MetricCatalog reports are written under `statistics/reports/<tag>/metric-catalog/` so they do not overwrite ReexecutionCatalog reports.

`statistics/lib/` contains `MetricsRunner.jar`, `Alloy-6.1.0.jar`, `json-20180813.jar`, the SLF4J and Logback JARs, and `logback.xml`, moved from the older Alloy4Fun-page folder. The generator decompresses the four inputs into a temporary working directory for the Java metric printers, then creates the history summaries directly from the compressed models and instances files. Temporary uncompressed data is removed when the command exits. Allow at least 1.1 GB of temporary disk space for the 2026 export.

Outputs from the default ReexecutionCatalog run are written to `statistics/reports/<tag>/`; MetricCatalog runs use `statistics/reports/<tag>/metric-catalog/`. Each contains HTML/text reports and one `.log` summary per model. The summaries are a Python 3 adaptation of the old `prog.py`; they include derivation trees, daily execution outcomes, error/warning counts, and command-level counts. Keep `statistics/` out of the Zenodo upload.

Metric generation reparses the full export for each model and can take time. Passing `--model` limits a run to a single model.

To validate the anonymized entries with Alloy's metrics parser, run `bash statistics/validate.sh [MODEL_ID]`. It decompresses one model at a time into a temporary file and writes validation HTML under `statistics/validation/`. Omit the model ID to validate every model.

The old `process.sh` depended on these JARs in its working directory. Use the new statistics generator instead; do not copy the JARs back into the old folder.
