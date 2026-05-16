"""
B2: Add MissType column to visits.csv.

Roadmap ref: QW4. Four-value taxonomy chosen after a B2 data probe revealed
Status="Cancelled" rows (144) in addition to Completed (13,973) and
Missed (106). Cancelled is operationally distinct from a no-show (planned
non-occurrence with a documented Reason).

Derivation:
  Status="Completed"            -> None
  Status="Missed" + Duration=0  -> NoShow
  Status="Missed" + Duration>0  -> Late
  Status="Cancelled"            -> Cancelled

Additive: MissType appended at the end of each row; no other columns touched.
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

CSV_PATH = Path("aurora_ni_nhsct_dataset/visits.csv")
EXPECTED_ROWS = 14223


def derive_misstype(status: str, duration_mins: int) -> str:
    if status == "Completed":
        return "None"
    if status == "Cancelled":
        return "Cancelled"
    if status == "Missed":
        return "NoShow" if duration_mins == 0 else "Late"
    raise ValueError(f"unexpected Status: {status!r}")


def main() -> int:
    with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    if "MissType" in fieldnames:
        print("ERROR: MissType column already present — refusing to re-run", file=sys.stderr)
        return 1

    if len(rows) != EXPECTED_ROWS:
        print(f"ERROR: expected {EXPECTED_ROWS} rows, found {len(rows)}", file=sys.stderr)
        return 1

    fieldnames.append("MissType")

    anomalies = []
    for row in rows:
        status = row["Status"]
        try:
            dur = int(row["DurationMins"])
        except ValueError:
            anomalies.append((row["VisitID"], "non-integer DurationMins", row["DurationMins"]))
            row["MissType"] = "None"
            continue
        try:
            row["MissType"] = derive_misstype(status, dur)
        except ValueError as e:
            anomalies.append((row["VisitID"], str(e), status))
            row["MissType"] = "None"

    # Cross-check derived values against underlying fields.
    cross_check_failures = []
    for row in rows:
        mt = row["MissType"]
        dur_str = row["DurationMins"]
        dur = int(dur_str) if dur_str.lstrip("-").isdigit() else -1
        actual = row["ActualStart"]
        status = row["Status"]
        if mt == "NoShow":
            if dur != 0 or actual != "":
                cross_check_failures.append((row["VisitID"], "NoShow with dur>0 or ActualStart populated"))
            if status != "Missed":
                cross_check_failures.append((row["VisitID"], "NoShow with Status!=Missed"))
        elif mt == "Late":
            if dur == 0 or actual == "":
                cross_check_failures.append((row["VisitID"], "Late with dur=0 or ActualStart blank"))
            if status != "Missed":
                cross_check_failures.append((row["VisitID"], "Late with Status!=Missed"))
        elif mt == "Cancelled" and status != "Cancelled":
            cross_check_failures.append((row["VisitID"], "Cancelled MissType on non-Cancelled Status"))
        elif mt == "None" and status != "Completed":
            cross_check_failures.append((row["VisitID"], "None MissType on non-Completed Status"))

    with CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    # --- Report ---
    print("=== B2 regeneration report ===")
    print(f"Total rows: {len(rows)} (expected {EXPECTED_ROWS})")

    counts = Counter(r["MissType"] for r in rows)
    print("\nMissType distribution:")
    for value in ("None", "Late", "NoShow", "Cancelled"):
        print(f"  {value}: {counts.get(value, 0)}")
    unexpected = set(counts) - {"None", "Late", "NoShow", "Cancelled"}
    if unexpected:
        print(f"  WARNING: unexpected MissType values: {unexpected}")

    if anomalies:
        print(f"\nDerivation anomalies ({len(anomalies)}):")
        for vid, msg, extra in anomalies[:5]:
            print(f"  {vid}: {msg} ({extra})")
    else:
        print("\nDerivation anomalies: 0")

    if cross_check_failures:
        print(f"\nCross-check failures ({len(cross_check_failures)}):")
        for vid, msg in cross_check_failures[:10]:
            print(f"  {vid}: {msg}")
    else:
        print("Cross-check failures: 0")

    print("\nSanity (totals must match Status distribution):")
    print(f"  NoShow + Late = {counts.get('NoShow', 0) + counts.get('Late', 0)} (Status=Missed should be 106)")
    print(f"  Cancelled     = {counts.get('Cancelled', 0)} (Status=Cancelled should be 144)")
    print(f"  None          = {counts.get('None', 0)} (Status=Completed should be 13,973)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
