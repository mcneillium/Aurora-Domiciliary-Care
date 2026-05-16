"""
B3: Normalise DD/MM/YYYY date columns to ISO YYYY-MM-DD across 9 CSVs.

Roadmap ref: C1. Target state: ISO everywhere (except HH:MM time strings).

Affected files and columns:
  care_packages.csv      : StartDate, EndDate
  complaints.csv         : DateReceived, ResolvedDate
  expenses.csv           : Date
  mileage_claims.csv     : Date
  remittance_returns.csv : PeriodStart, PeriodEnd, SubmittedDate
  rota_runs_detail.csv   : Date
  staff.csv              : StartDate
  trust_payments.csv     : PaymentDate
  visits.csv             : VisitDate

NOT touched:
  visits.PlannedStart, visits.ActualStart  -- HH:MM time strings (text), not dates.

Idempotent: re-running on already-ISO data is a no-op (reported as 'already_iso').
"""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path("aurora_ni_nhsct_dataset")

CONVERSIONS: dict[str, list[str]] = {
    "care_packages.csv":      ["StartDate", "EndDate"],
    "complaints.csv":         ["DateReceived", "ResolvedDate"],
    "expenses.csv":           ["Date"],
    "mileage_claims.csv":     ["Date"],
    "remittance_returns.csv": ["PeriodStart", "PeriodEnd", "SubmittedDate"],
    "rota_runs_detail.csv":   ["Date"],
    "staff.csv":              ["StartDate"],
    "trust_payments.csv":     ["PaymentDate"],
    "visits.csv":             ["VisitDate"],
}

DD_MM_YYYY = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
ISO_YMD    = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def convert_value(val: str) -> tuple[str, str]:
    """Return (new_value, status). status in {converted, blank, already_iso, invalid}."""
    val = val.strip()
    if val == "":
        return val, "blank"
    m = DD_MM_YYYY.match(val)
    if m:
        dd, mm, yyyy = m.groups()
        return f"{yyyy}-{mm}-{dd}", "converted"
    if ISO_YMD.match(val):
        return val, "already_iso"
    return val, "invalid"


def process_file(filename: str, columns: list[str]) -> dict:
    path = ROOT / filename
    counters: Counter = Counter()
    invalid_samples: list[tuple[str, str, str]] = []

    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    missing_cols = [c for c in columns if c not in (fieldnames or [])]
    if missing_cols:
        return {"file": filename, "error": f"missing columns {missing_cols}"}

    for line_no, row in enumerate(rows, start=2):  # +1 header, +1 to make it 1-indexed file line
        for col in columns:
            new_val, status = convert_value(row[col])
            counters[(col, status)] += 1
            if status == "invalid" and len(invalid_samples) < 3:
                invalid_samples.append((str(line_no), col, row[col]))
            row[col] = new_val

    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    return {
        "file": filename,
        "row_count": len(rows),
        "counters": dict(counters),
        "invalid_samples": invalid_samples,
    }


def main() -> int:
    print("=== B3 ISO date normalisation report ===\n")
    any_invalid = False
    total_converted = 0
    total_already_iso = 0
    total_blank = 0

    for filename, cols in CONVERSIONS.items():
        result = process_file(filename, cols)
        if "error" in result:
            print(f"ERROR in {filename}: {result['error']}")
            return 1
        print(f"{filename}  ({result['row_count']} rows)")
        for (col, status), count in sorted(result["counters"].items()):
            print(f"  {col}: {status}={count}")
            if status == "converted":
                total_converted += count
            elif status == "already_iso":
                total_already_iso += count
            elif status == "blank":
                total_blank += count
        if result["invalid_samples"]:
            any_invalid = True
            print(f"  INVALID samples:")
            for line_no, col, val in result["invalid_samples"]:
                print(f"    line {line_no} col {col}: {val!r}")
        print()

    print(f"Totals: converted={total_converted}, already_iso={total_already_iso}, blank={total_blank}")

    # --- Anchored spot-check: V0000001 in visits.csv.
    # Pre-B3 value: 25/08/2025. Post-B3 expected: 2025-08-25.
    print("\n--- Anchored spot-check ---")
    with (ROOT / "visits.csv").open("r", encoding="utf-8") as f:
        next(f)  # header
        for line in f:
            if line.startswith("V0000001,"):
                fields = line.rstrip("\r\n").split(",")
                visit_date = fields[4]
                print(f"V0000001 VisitDate: {visit_date} (expected 2025-08-25)")
                if visit_date != "2025-08-25":
                    print("  FAIL")
                    return 1
                print(f"  PASS — V0000001 is anchored to 2025-08-25 in the regenerated CSV.")
                print(f"  Refresh-check instruction: filter visits-by-week chart to week of 2025-08-25;")
                print(f"  V0000001 (client C020, run R250825001, carer S050) should appear on Mon 25 Aug 2025.")
                break

    if any_invalid:
        print("\nWARNING: invalid date strings encountered. Manual review needed.")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
