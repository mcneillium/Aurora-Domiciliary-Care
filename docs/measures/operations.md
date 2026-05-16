# Operations measures

Operational KPIs derived from `Visits` — punctuality, missed visits, and call-monitoring quality. These feed the Executive KPI page and the Operations dashboard. Times in `Visits[PlannedStart]` / `Visits[ActualStart]` are `HH:MM` text and must be parsed to minutes-since-midnight inside DAX.

## Contents

- [On-Time % (5 min)](#on-time--5-min) — fix for the Executive KPI tile that currently renders `--`.

---

## On-Time % (5 min)

The Executive KPI tile `On-Time % (5 min)` renders blank, almost certainly because the current measure divides by zero (no `DIVIDE` fallback) or filters out every row. Replace its body with the block below.

**Before pasting**, do one of:

1. Delete the existing `On-Time % (5 min)` measure (Modeling pane > right-click > Delete) and paste this in fresh, **or**
2. Paste this under a temporary name (`On-Time % (5 min) v2`), confirm the tile renders, then delete the old one and rename `v2` back to `On-Time % (5 min)`.

The numerator reuses the existing `[On-Time Visits]` measure shown in `Screenshots/aurora_measure_example_1.png` (home table: `Audits`, body counts `Visits[Status] = "Completed"` with `ActMin - PlanMin <= 5`). **Confirm `[On-Time Visits]` still exists in the model before pasting** — if it was renamed or deleted, use the self-contained variant further down instead.

### Variant A — reuses `[On-Time Visits]` (preferred)

```dax
// Target table: Audits
// Measure name: On-Time % (5 min)
// Display folder: Operations\Punctuality
// Format string: 0.00%
// Answers: Of completed visits in the current filter context, what share started within 5 minutes of the planned time?

On-Time % (5 min) =
VAR CompletedCount =
    CALCULATE (
        COUNTROWS ( Visits ),
        Visits[Status] = "Completed",
        NOT ISBLANK ( Visits[ActualStart] ),
        NOT ISBLANK ( Visits[PlannedStart] )
    )
RETURN
    DIVIDE ( [On-Time Visits], CompletedCount )
```

### Variant B — self-contained (use if `[On-Time Visits]` is missing)

```dax
// Target table: Audits
// Measure name: On-Time % (5 min)
// Display folder: Operations\Punctuality
// Format string: 0.00%
// Answers: Of completed visits in the current filter context, what share started within 5 minutes of the planned time?

On-Time % (5 min) =
VAR OnTimeCount =
    COUNTROWS (
        FILTER (
            Visits,
            Visits[Status] = "Completed"
                && NOT ISBLANK ( Visits[ActualStart] )
                && NOT ISBLANK ( Visits[PlannedStart] )
                && (
                    ( VALUE ( LEFT ( Visits[ActualStart], 2 ) ) * 60
                        + VALUE ( MID ( Visits[ActualStart], 4, 2 ) ) )
                    - ( VALUE ( LEFT ( Visits[PlannedStart], 2 ) ) * 60
                        + VALUE ( MID ( Visits[PlannedStart], 4, 2 ) ) )
                ) <= 5
        )
    )
VAR CompletedCount =
    CALCULATE (
        COUNTROWS ( Visits ),
        Visits[Status] = "Completed",
        NOT ISBLANK ( Visits[ActualStart] ),
        NOT ISBLANK ( Visits[PlannedStart] )
    )
RETURN
    DIVIDE ( OnTimeCount, CompletedCount )
```

### Why this fixes the `--` tile

- `DIVIDE` returns BLANK when the denominator is zero rather than raising an error or returning Infinity; BLANK renders as an empty tile but never as the literal `--` glyph that Power BI shows for error states.
- The denominator explicitly excludes `Missed` (106 rows) and `Cancelled` (144 rows), which is the correct on-time-rate definition — late arrival is only meaningful for visits that actually happened.
- The numerator's `NOT ISBLANK` guards prevent the `VALUE(LEFT(...))` parse from erroring on null actual-start times (which would propagate as a row-level error and blank the whole measure).
- Format string `0.00%` multiplies by 100 at display time, so `0.9345` shows as `93.45%`.

### Gaps to flag

- This measure assumes the column names `Visits[Status]`, `Visits[PlannedStart]`, `Visits[ActualStart]` match `aurora_relationship_pbi.png` and the data dictionary. If the model uses `Visits[VisitStatus]` or similar, adjust accordingly.
- If you've kept the `Visits[MissType]` column from B2, an equivalent denominator filter is `Visits[MissType] <> "Cancelled" && Visits[MissType] <> "NoShow"` — functionally the same as `Status = "Completed"` today but slightly more robust if Status values change later.
