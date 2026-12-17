#!/usr/bin/env python3
import argparse
import contextlib
import datetime
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path


def read_json_lines(path):
    if path.suffix == ".gz":
        stream_context = gzip.open(path, "rt", encoding="utf-8")
    else:
        stream_context = path.open(encoding="utf-8")
    with stream_context as stream:
        for line in stream:
            yield json.loads(line)


def parse_time(value):
    formats = (
        "%Y-%m-%d %H:%M:%S",
        "%m/%d/%Y, %I:%M:%S %p",
    )
    for time_format in formats:
        try:
            return datetime.datetime.strptime(value, time_format)
        except ValueError:
            pass
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"Unrecognized entry timestamp: {value!r}") from error


def add_status(counts, date, status):
    previous = counts.get(date, (0, 0, 0, 0))
    counts[date] = tuple(old + new for old, new in zip(previous, status))


def entry_status(entry):
    if "sat" not in entry:
        return (0, 0, 0, 1)
    if entry["sat"] == -1:
        return (0, 0, 1, 0)
    if entry["sat"] == 1:
        return (0, 1, 0, 0)
    return (1, 0, 0, 0)


def summarize(root_id, entries, instance_model_ids):
    children = defaultdict(list)
    for entry_id, entry in entries.items():
        parent = entry.get("derivationOf")
        if parent in entries:
            children[parent].append(entry_id)

    def walk(entry_id, depth):
        if entry_id in instance_model_ids:
            print("instance found")

        dates = {}
        successes = {}
        failures = {}
        warnings_zero = []
        warnings_one = []
        errors = []
        if depth:
            entry_date = str(parse_time(entries[entry_id]["time"]).date())
            add_status(dates, entry_date, entry_status(entries[entry_id]))

        total = {"*": 0}
        summary = {}
        for child_id in children.get(entry_id, []):
            child = entries[child_id]
            result = None
            if "cmd_n" in child:
                result = (child["cmd_n"], child["sat"], child["cmd_c"])
                if child["sat"] == 1:
                    failures[child["cmd_n"]] = failures.get(child["cmd_n"], 0) + 1
                elif child["sat"] == 0:
                    successes[child["cmd_n"]] = successes.get(child["cmd_n"], 0) + 1
            if "msg" in child:
                result = (child["msg"], child["sat"], -1)
                if child["sat"] == -1:
                    errors.append(child["msg"])
                elif child["sat"] == 1:
                    warnings_one.append(child["msg"])
                else:
                    warnings_zero.append(child["msg"])

            print(" " * (depth * 4) + child_id + " " + str(result))
            (
                child_summary,
                _,
                child_dates,
                child_errors,
                child_warnings_zero,
                child_warnings_one,
                child_successes,
                child_failures,
            ) = walk(child_id, depth + 1)
            errors.extend(child_errors)
            warnings_zero.extend(child_warnings_zero)
            warnings_one.extend(child_warnings_one)
            for key, value in child_summary.items():
                summary[key] = summary.get(key, 0) + value
            for date, value in child_dates.items():
                add_status(dates, date, value)
            for command, value in child_successes.items():
                successes[command] = successes.get(command, 0) + value
            for command, value in child_failures.items():
                failures[command] = failures.get(command, 0) + value

            summary[result] = summary.get(result, 0) + 1
            child_summary[result] = child_summary.get(result, 0) + 1
            if depth == 0:
                total["*"] += 1
                execution_count = 0
                passed_checks = []
                for key, value in child_summary.items():
                    if key is None:
                        total["Shared"] = total.get("Shared", 0) + 1
                    else:
                        execution_count += value
                    if key is not None and key[2] is True and key[1] == 0:
                        passed_checks.append(key[0])
                check_count = len(passed_checks)
                ratios = total.get("ratio", [])
                if execution_count:
                    ratios.append(check_count / float(execution_count))
                total["ratio"] = ratios
                total[check_count] = total.get(check_count, 0) + 1

        return (
            summary,
            total,
            dates,
            errors,
            warnings_zero,
            warnings_one,
            successes,
            failures,
        )

    (
        summary,
        total,
        dates,
        errors,
        warnings_zero,
        warnings_one,
        successes,
        failures,
    ) = walk(root_id, 0)

    executions = sum(count for key, count in summary.items() if key is not None)
    shares = summary.get(None, 0)
    ratios = total.get("ratio", [])
    total["ratio"] = sum(ratios) / len(ratios) if ratios else 0
    print(
        {
            "Shares": shares,
            "Execs": executions,
            "Errors": len(errors),
            "Warnings 0": len(warnings_zero),
            "Warnings 1": len(warnings_one),
        }
    )
    print(total)
    for date in sorted(dates):
        values = dates[date]
        print(f"{date}\t{values[0]}\t{values[1]}\t{values[2]}\t{values[3]}")
    for check_count in range(21):
        print(f"{check_count}\t{total.get(check_count, 0)}")

    for command in sorted(successes.keys() | failures.keys()):
        print(f"{command}\t{successes.get(command, 0)}\t{failures.get(command, 0)}")

    print("* Errors")
    for message, count in Counter(errors).items():
        print(f"{message!r}\t{count}")
    print("* Warnings")
    for message, count in Counter(warnings_zero + warnings_one).items():
        print(f"{message!r}\t{count}")


def main():
    parser = argparse.ArgumentParser(description="Write legacy-style per-model history summaries.")
    parser.add_argument("models_json", type=Path)
    parser.add_argument("instances_json", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("model_ids", nargs="+")
    args = parser.parse_args()

    selected = set(args.model_ids)
    entries_by_original = {model_id: {} for model_id in args.model_ids}
    for entry in read_json_lines(args.models_json):
        original = entry.get("original")
        if original in selected:
            entries_by_original[original][entry["_id"]] = entry

    instance_model_ids = {
        entry["model_id"]
        for entry in read_json_lines(args.instances_json)
        if "model_id" in entry
    }

    for model_id in args.model_ids:
        entries = entries_by_original[model_id]
        if model_id not in entries:
            raise ValueError(f"Base entry {model_id!r} is missing from {args.models_json}")
        report_path = args.output_dir / f"{model_id}.log"
        with report_path.open("w", encoding="utf-8") as report, contextlib.redirect_stdout(report):
            summarize(model_id, entries, instance_model_ids)
        print(f"Wrote {report_path}")


if __name__ == "__main__":
    main()
