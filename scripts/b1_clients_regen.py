"""
B1: clients.csv full clean — postcodes, Town reassignment, Gender, FundingSource.

Roadmap refs: C2 (postcode rebuild), QW2 (FundingSource mix), QW3 (Gender from Forename).
Deterministic: seeded RNG so the regeneration is reproducible.

Reads aurora_ni_nhsct_dataset/clients.csv, writes back in place, prints a
verification report to stdout. No external dependencies.
"""
from __future__ import annotations

import csv
import random
import sys
from collections import Counter
from pathlib import Path

SEED = 20260516
CSV_PATH = Path("aurora_ni_nhsct_dataset/clients.csv")

# Town → (list of valid BT areas for that town, NHSCT locality).
# Multi-area entries cover towns that span districts in real NI postcode geography.
TOWN_LOOKUP: dict[str, tuple[list[str], str]] = {
    "Ahoghill":      (["BT42"],                "Antrim/Ballymena"),
    "Antrim":        (["BT41"],                "Antrim/Ballymena"),
    "Ballycastle":   (["BT54"],                "Causeway"),
    "Ballyclare":    (["BT39"],                "East Antrim"),
    "Ballymena":     (["BT42", "BT43", "BT44"], "Antrim/Ballymena"),
    "Ballymoney":    (["BT53"],                "Causeway"),
    "Bellaghy":      (["BT45"],                "Mid Ulster"),
    "Bushmills":     (["BT57"],                "Causeway"),
    "Carrickfergus": (["BT38"],                "East Antrim"),
    "Coagh":         (["BT80"],                "Mid Ulster"),
    "Coleraine":     (["BT51", "BT52"],        "Causeway"),
    "Cookstown":     (["BT80"],                "Mid Ulster"),
    "Cullybackey":   (["BT42", "BT43"],        "Antrim/Ballymena"),
    "Garvagh":       (["BT51"],                "Causeway"),
    "Greenisland":   (["BT38"],                "East Antrim"),
    "Larne":         (["BT40"],                "East Antrim"),
    "Maghera":       (["BT46"],                "Mid Ulster"),
    "Magherafelt":   (["BT45"],                "Mid Ulster"),
    "Moneymore":     (["BT45"],                "Mid Ulster"),
    "Portglenone":   (["BT44"],                "Antrim/Ballymena"),
    "Portrush":      (["BT56"],                "Causeway"),
    "Portstewart":   (["BT55"],                "Causeway"),
    "Randalstown":   (["BT41"],                "Antrim/Ballymena"),
    "Toomebridge":   (["BT41"],                "Antrim/Ballymena"),
    "Whitehead":     (["BT38"],                "East Antrim"),
}

# User decision: drop Newtownabbey, redistribute 16 rows across the three
# East Antrim coastal towns. Order matches the recommended 6/5/5 split
# (Carrickfergus / Larne / Greenisland) applied row-by-row in ClientID order.
NEWTOWNABBEY_REASSIGN: dict[str, str] = {
    "C016": "Carrickfergus",
    "C024": "Larne",
    "C041": "Greenisland",
    "C053": "Carrickfergus",
    "C086": "Larne",
    "C091": "Greenisland",
    "C129": "Carrickfergus",
    "C136": "Larne",
    "C195": "Greenisland",
    "C209": "Carrickfergus",
    "C221": "Larne",
    "C243": "Greenisland",
    "C257": "Carrickfergus",
    "C282": "Larne",
    "C294": "Carrickfergus",
    "C297": "Greenisland",
}

# Forename → default Gender. Covers every distinct forename in clients.csv.
FORENAME_GENDER: dict[str, str] = {
    "Amelia": "F", "Barbara": "F", "Chloe": "F", "Elizabeth": "F",
    "Emily": "F", "Emma": "F", "Grace": "F", "Jessica": "F",
    "Karen": "F", "Linda": "F", "Mary": "F", "Mia": "F",
    "Nancy": "F", "Patricia": "F", "Sarah": "F", "Sophia": "F",
    "Sophie": "F", "Susan": "F",
    "Charles": "M", "Christopher": "M", "Daniel": "M", "David": "M",
    "Harry": "M", "Jack": "M", "John": "M", "Joseph": "M",
    "Liam": "M", "Michael": "M", "Noah": "M", "Oliver": "M",
    "Richard": "M", "Thomas": "M", "William": "M",
}

# Deliberate Gender mismatches disabled per user decision on B1:
# Gender is purely name-derived. Empty set = no mismatches applied.
DELIBERATE_MISMATCHES: set[str] = set()

FUNDING_MIX = (
    ["Trust-Commissioned"] * 225
    + ["Direct Payment"] * 45
    + ["Self-Funded"] * 30
)

# UK postcode inward-code letters exclude C, I, K, M, O, V (visual ambiguity).
INWARD_LETTERS = "ABDEFGHJLNPQRSTUWXYZ"


def gen_postcode(rng: random.Random, town: str) -> str:
    areas, _ = TOWN_LOOKUP[town]
    area = rng.choice(areas)
    district = str(rng.randint(0, 9))
    letters = rng.choice(INWARD_LETTERS) + rng.choice(INWARD_LETTERS)
    return f"{area} {district}{letters}"


def main() -> int:
    rng = random.Random(SEED)

    with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    if len(rows) != 300:
        print(f"ERROR: expected 300 rows, found {len(rows)}", file=sys.stderr)
        return 1

    # 1) Newtownabbey reassignment.
    nwa_processed = 0
    for row in rows:
        if row["Town"] == "Newtownabbey":
            target = NEWTOWNABBEY_REASSIGN.get(row["ClientID"])
            if target is None:
                print(f"ERROR: Newtownabbey row {row['ClientID']} not in NEWTOWNABBEY_REASSIGN", file=sys.stderr)
                return 1
            row["Town"] = target
            nwa_processed += 1

    if nwa_processed != 16:
        print(f"ERROR: expected 16 Newtownabbey rows, processed {nwa_processed}", file=sys.stderr)
        return 1

    # 2) Postcode rebuild from Town → BT-area lookup + locality reconciliation.
    locality_mismatches = []
    for row in rows:
        town = row["Town"]
        if town not in TOWN_LOOKUP:
            print(f"ERROR: Town {town!r} (ClientID {row['ClientID']}) not in lookup", file=sys.stderr)
            return 1
        _, expected_locality = TOWN_LOOKUP[town]
        if row["CommissionerLocality"] != expected_locality:
            locality_mismatches.append(
                (row["ClientID"], town, row["CommissionerLocality"], expected_locality)
            )
            row["CommissionerLocality"] = expected_locality
        row["Postcode"] = gen_postcode(rng, town)

    # 3) Gender regeneration from Forename, with three documented deliberate mismatches.
    gender_unknowns = []
    deliberate_log = []
    for row in rows:
        fn = row["Forename"]
        default = FORENAME_GENDER.get(fn)
        if default is None:
            gender_unknowns.append((row["ClientID"], fn))
            continue
        if row["ClientID"] in DELIBERATE_MISMATCHES:
            applied = "F" if default == "M" else "M"
            row["Gender"] = applied
            deliberate_log.append((row["ClientID"], row["FullName"], fn, default, applied))
        else:
            row["Gender"] = default

    # 4) FundingSource mix (75% / 15% / 10%) via seeded shuffle.
    shuffled_indices = list(range(len(rows)))
    rng.shuffle(shuffled_indices)
    for assign_idx, row_idx in enumerate(shuffled_indices):
        rows[row_idx]["FundingSource"] = FUNDING_MIX[assign_idx]

    # Write back.
    with CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    # --- Verification report ---
    print("=== B1 regeneration report ===")
    print(f"Total rows: {len(rows)}")

    # Postcode-end check.
    bad_endings = []
    for r in rows:
        pc = r["Postcode"]
        # Expected: "BT## #LL" — last two chars should be alpha+alpha.
        if len(pc) < 2 or not (pc[-1].isalpha() and pc[-2].isalpha() and pc[-1].isupper() and pc[-2].isupper()):
            bad_endings.append(r["ClientID"])
    print(f"Postcodes ending in digit+letter+letter: {len(rows) - len(bad_endings)}/{len(rows)}")
    if bad_endings:
        print(f"  BAD: first 10 → {bad_endings[:10]}")

    # BT-area distribution.
    bt_areas = Counter(r["Postcode"].split()[0] for r in rows)
    print("\nBT-area distribution:")
    for area in sorted(bt_areas):
        print(f"  {area}: {bt_areas[area]}")

    # Town distribution.
    town_counts = Counter(r["Town"] for r in rows)
    print(f"\nDistinct towns: {len(town_counts)} (expected 25)")
    if "Newtownabbey" in town_counts:
        print(f"  ERROR: Newtownabbey still has {town_counts['Newtownabbey']} rows")
    # Show the three swap-target towns specifically.
    for t in ("Carrickfergus", "Larne", "Greenisland"):
        print(f"  {t}: {town_counts.get(t, 0)}")

    # Locality reconciliation.
    if locality_mismatches:
        print(f"\nLocality reconciliations: {len(locality_mismatches)}")
        for cid, town, old, new in locality_mismatches[:10]:
            print(f"  {cid} {town}: {old} -> {new}")
    else:
        print("\nLocality reconciliations: 0 (all Town/CommissionerLocality pairs were already consistent)")

    # Gender distribution.
    gender_counts = Counter(r["Gender"] for r in rows)
    print(f"\nGender distribution: {dict(gender_counts)}")
    if gender_unknowns:
        print(f"  WARNING: forenames without gender mapping: {gender_unknowns}")

    # Deliberate Gender mismatches.
    print(f"\nDeliberate Gender mismatches ({len(deliberate_log)}):")
    for cid, fullname, fn, default, applied in deliberate_log:
        print(f"  {cid} {fullname}: Forename={fn} (default {default}), Gender set to {applied}")

    # FundingSource distribution.
    fs_counts = Counter(r["FundingSource"] for r in rows)
    print(f"\nFundingSource distribution: {dict(fs_counts)}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
