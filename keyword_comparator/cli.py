"""Command line: run the comparator on a CSV of notes, or score it against labels."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import platform
import sys
from importlib import metadata
from pathlib import Path

from .hashing import combined_hash, frozen_hashes, sha256_file


def _versions() -> dict[str, str]:
    out = {"python": platform.python_version()}
    for pkg in ("medspacy", "spacy", "PyRuSH", "PyYAML"):
        try:
            out[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            out[pkg] = "not installed"
    return out


def cmd_run(args) -> int:
    from .matcher import KeywordComparator

    csv.field_size_limit(sys.maxsize)
    in_path, out_path = Path(args.input), Path(args.output)
    manifest_path = Path(args.manifest) if args.manifest else out_path.with_suffix(".manifest.json")

    # Check identifiers before anything is classified.
    seen, n_rows = set(), 0
    with open(in_path, newline="", encoding=args.encoding) as fh:
        reader = csv.DictReader(fh)
        for col in (args.id_col, args.text_col):
            if col not in (reader.fieldnames or []):
                print(f"Column '{col}' not found. Columns: {reader.fieldnames}", file=sys.stderr)
                return 2
        for row in reader:
            n_rows += 1
            key = row[args.id_col]
            if key in seen:
                print(f"Stopped: identifier repeated in input (row {n_rows + 1}).", file=sys.stderr)
                return 2
            seen.add(key)
    del seen

    kc = KeywordComparator()
    hashes = frozen_hashes()
    cats = kc.categories
    fields = [args.id_col, "keyword_flag", "categories"] + [f"kw_{c}" for c in cats] + ["n_matches", "n_counted"]
    if args.spans:
        fields.append("matches_json")

    n_flag = n_empty = 0
    per_cat = {c: 0 for c in cats}
    with open(in_path, newline="", encoding=args.encoding) as fin, \
            open(out_path, "w", newline="", encoding="utf-8") as fout:
        reader = csv.DictReader(fin)
        writer = csv.DictWriter(fout, fieldnames=fields)
        writer.writeheader()
        for i, row in enumerate(reader, 1):
            text = row[args.text_col]
            if text is None or not text.strip():
                n_empty += 1
            r = kc.classify(text)
            n_flag += r.keyword_flag
            out = {args.id_col: row[args.id_col], "keyword_flag": r.keyword_flag,
                   "categories": ";".join(r.categories), "n_matches": r.n_matches,
                   "n_counted": r.n_counted}
            for c in cats:
                hit = int(c in r.categories)
                out[f"kw_{c}"] = hit
                per_cat[c] += hit
            if args.spans:
                out["matches_json"] = r.matches_json()
            writer.writerow(out)
            if args.progress and i % args.progress == 0:
                print(f"{i}/{n_rows}", file=sys.stderr)

    manifest = {
        "tool": "scanstroke-keyword-comparator",
        "run_started_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "combined_hash": combined_hash(hashes),
        "file_hashes": hashes,
        "versions": _versions(),
        "context_rules": {"medspacy_default": kc.n_default_rules, "removed": kc.n_removed, "added": kc.n_added},
        "config": kc.config,
        "input": {"file": in_path.name, "sha256": sha256_file(in_path), "rows": n_rows, "empty_notes": n_empty},
        "output": {"file": out_path.name, "sha256": sha256_file(out_path), "spans_written": bool(args.spans)},
        "counts": {"keyword_positive": n_flag, "by_category": per_cat},
    }
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
    print(f"{n_rows} notes, {n_flag} keyword-positive, {n_empty} empty. Manifest: {manifest_path}")
    return 0


def _wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def cmd_evaluate(args) -> int:
    """Agreement with a reference label (for example the pilot neurologist label)."""
    pred = {}
    with open(args.pred, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            pred[row[args.id_col]] = int(row["keyword_flag"])
    tp = fp = fn = tn = missing = 0
    with open(args.labels, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            key = row[args.id_col]
            if key not in pred:
                missing += 1
                continue
            y = int(row[args.label_col])
            p = pred[key]
            tp += p and y
            fp += p and not y
            fn += (not p) and y
            tn += (not p) and (not y)

    def line(name, k, n):
        lo, hi = _wilson(k, n)
        v = k / n if n else float("nan")
        return f"{name}: {k}/{n} = {v:.3f} (95% CI {lo:.3f} to {hi:.3f}, Wilson)"

    print(f"TP {tp}  FP {fp}  FN {fn}  TN {tn}  (labels with no prediction: {missing})")
    print(line("Sensitivity", tp, tp + fn))
    print(line("Specificity", tn, tn + fp))
    print(line("PPV", tp, tp + fp))
    print(line("Flag rate", tp + fp, tp + fp + fn + tn))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="keyword_comparator")
    sub = ap.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="classify a CSV of triage notes")
    run.add_argument("--input", required=True)
    run.add_argument("--output", required=True)
    run.add_argument("--id-col", default="presentation_id")
    run.add_argument("--text-col", default="triage_note")
    run.add_argument("--encoding", default="utf-8-sig")
    run.add_argument("--manifest", default=None)
    run.add_argument("--spans", action="store_true",
                     help="also write the matched text of each term (handle the output as identifiable)")
    run.add_argument("--progress", type=int, default=0, help="print progress every N notes")
    run.set_defaults(func=cmd_run)

    ev = sub.add_parser("evaluate", help="sensitivity and specificity against a reference label")
    ev.add_argument("--pred", required=True)
    ev.add_argument("--labels", required=True)
    ev.add_argument("--id-col", default="presentation_id")
    ev.add_argument("--label-col", default="label")
    ev.set_defaults(func=cmd_evaluate)

    args = ap.parse_args(argv)
    return args.func(args)
