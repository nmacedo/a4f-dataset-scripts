# Alloy4Fun Dataset Scripts

This repository contains scripts for preparing Alloy4Fun submission datasets.
The raw source export and model-ID list are private local inputs and not
included in this GitHub repository. A prepared, anonymized dataset for a
selected set of models is published separately on
[Zenodo](https://doi.org/10.5281/zenodo.25297510).

## Prepare local source inputs

The workflow uses local `source/models.txt`, which lists the selected
challenge model IDs, one per line (a model ID is distinct from its permalink
token).

If you have access to a local Alloy4Fun installation, obtain the complete
gzip-compressed JSON Lines export (`models_<date>.json.gz`) through its
authorized data-export process. It must include the selected models'
baseline entries and submissions.

If you do not have access to the internal export, an owner of a model with
secrets can export its entry tree through the Alloy4Fun GUI. Export one JSON
file for every ID in `source/models.txt` and save them under
`source/gui-exports/`. These GUI exports are nested trees, so they cannot be
concatenated directly.
Merge and flatten them into the gzip-compressed JSON Lines format expected by
the preparation script:

```sh
python3 preparation/merge_gui_exports.py
```

The script checks that each listed model has exactly one tree export, removes
the tree-only `children` and `depth` fields, and writes the combined private
input to `source/models_gui.jsonl.gz`.

## Prepare release entries

Run the preparation script from the repository root passing JSON archive:
```sh
python3 preparation/prepare_entries.py source/<models_json.gz>
```

`preparation/prepare_entries.py` reads `source/models.txt`, selects entries
for those model IDs, removes student-added code comments while retaining
comments in the baseline models, validates the resulting JSON Lines, and
writes compressed files to `dataset-release/entries/`. It uses Python's
standard library. Generated entries are named `<model-ID>.jsonl.gz`, with one
JSON object per line. Review the anonymized outputs before publishing them.

## Optional statistics tools

The `statistics/` scripts generate Alloy4Fun metric reports and validate
prepared entries. They are not required to prepare the Zenodo dataset. Metrics
generation additionally requires the source export files and `MetricsRunner`
Java dependencies, which are not distributed in this repository. Statistics
uses four source exports (`models`, `links`, `instances`, and `navs`),
which are currently not accessible via the GUI.