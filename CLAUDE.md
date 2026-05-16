# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A **portfolio/demo analytics project**, not an application. There is no build, lint, or test pipeline — the repo is a bundle of synthetic data and BI artefacts demonstrating a domiciliary care analytics platform.

Three layers:

1. **`aurora_ni_nhsct_dataset/`** — 17 CSVs that act as the source of truth, plus `aurora_nhsct.pbix` (the published Power BI model).
2. **`Aurora_NI_Analyst_Toolkit.xlsx`** — Excel workbook with six tabs (Overview_KPIs, Operations, Runs_Rotas, Workforce, Finance, Compliance) showing the same data as static values plus charts. **Inert**: no formulas, defined names, data validations, macros, Power Query, or pivot tables — purely a presentation layer. Screenshots in `Screenshots/aurora_*_excel.png` show each tab. The `aurora_pq_editor.png` screenshot is from Power BI Desktop, not this workbook.
3. **`Screenshots/`** — rendered views of the dashboards (`*_pbi.png`, `*_pbi_mobile.png`), Power Query editor (`aurora_pq_editor.png`), the model relationship diagram (`aurora_relationship_pbi.png`), and example DAX measures (`aurora_measure_example_*.png`). Use these as the reference for what the BI layer is supposed to look like — there is no other spec. `aurora_dashboard_ops_pbi_v1_draft.png` is an earlier-iteration draft of the Operations page retained alongside the current `aurora_dashboard_ops_pbi.png` for before/after comparison.

All data is synthetic & anonymised; the domain is **Northern Ireland / NHSCT** (Northern Health & Social Care Trust). Localities are Antrim/Ballymena, Causeway, Mid Ulster, East Antrim. Phone numbers use the `028` prefix, postcodes are `BT*`, staff emails use `@aurora.care` (this is deliberate — it's the key for Power BI Row-Level Security demos).

## Data model (high level)

The CSVs form a star-ish schema centred on **visits**. Joining keys:

- `clients.ClientID` → `care_packages`, `visits`, `remittance_returns`, `complaints`, `incidents`, `rota_runs_detail`
- `staff.StaffID` → `visits`, `run_assignments` (Primary/Secondary), `mileage_claims`, `expenses`, `training_records`, `incidents.ReportedByStaffID`
- `runs.RunID` → `visits`, `run_assignments`, `rota_runs_detail` (one run = a carer's shift on a date; rota_runs_detail is the planned sequence, visits are the executed calls)
- `remittance_returns.ReturnID` → `trust_payments` (a return is what Aurora claims from the Trust; a payment is what came back, possibly with a Variance)

Visit-level analytics fields worth knowing about:

- **Pay banding**: `Band` (Day/Evening/Night), `Weekend` (bool), `BandMultiplier` — drives the uplift logic mirrored in `remittance_returns`.
- **ECM (Electronic Call Monitoring)**: `GPSCheckPassed`, `CallType` (AM/Lunch/Tea/Bed), `TravelMinutes`, `ActualStart` vs `PlannedStart`, `Missed`, `Verified`. These are the inputs to the QA and Ops dashboards.

`kpi_metrics.csv` and `audits.csv` are sparse (5 / 8 rows); `rqia_inspections.csv` has just 3 rows — these are dimension/reference tables, not facts.

## Gotchas that will bite you

- **Mixed date formats across CSVs.** Three buckets:
  - **ISO `YYYY-MM-DD`**: `audits`, `clients`, `incidents`, `rqia_inspections`, `runs`, `training_records.DateCompleted`, `training_records.ExpiresOn`.
  - **`DD/MM/YYYY`**: `care_packages`, `complaints`, `expenses`, `mileage_claims`, `remittance_returns`, `rota_runs_detail`, `staff.StartDate`, `trust_payments`, `visits.VisitDate`.
  - **`HH:MM` time strings (not dates)**: `visits.PlannedStart`, `visits.ActualStart` — stored as text, which is why measure DAX has to parse them (see `aurora_measure_example_1.png`).

  When editing Power Query steps or writing pandas/DAX, set the locale explicitly per source — don't trust auto-detect. The `aurora_pq_editor.png` screenshot shows how the existing model handles this. **Target state is ISO everywhere** (roadmap item C1) — until then, treat the bucket lists above as authoritative.
- **`trust_payments.csv` has 6 trailing empty columns** in the header (`...Notes,,,,,,`). Real columns end at `Notes`. Any new Power Query against it needs to drop these or it'll widen the table.
- **`clients.csv` Gender is randomised, not name-derived.** Examples in the first 14 rows: Karen Kelly (C001)=M, David Doherty (C005)=F, Susan Brown (C007)=M, Susan Thompson (C009)=M, Michael Murphy (C011)=F, William Moore (C012)=F. The generator picked Gender independently of Forename across all 300 rows. Roadmap item QW3 regenerates this from a Forename→Gender lookup (keeping 2–3 deliberate mismatches so the column isn't suspiciously perfect). Until then, treat Gender as unusable for name-vs-gender analysis.
- **`clients.csv` postcodes are structurally invalid.** All 300 postcodes end in `digit+letter+digit` (e.g. `BT56 9A5`, `BT44 4G2`). Real UK postcodes end in `digit+letter+letter` (e.g. `BT56 9AB`). Separately, the BT area number is not derived from Town: Ballymoney appears with BT56 and BT38 (should be BT53), Bushmills with BT56 (should be BT57), Larne with BT38 (should be BT40), Carrickfergus with BT44 (should be BT38). Roadmap item C2 rebuilds postcodes from a town→BT-area lookup.
- **`clients.FundingSource` is the literal string `"Northern Health & Social Care Trust"` on all 300 rows.** Dead column — provides no commissioner-mix signal. Roadmap item QW2 introduces a Trust-Commissioned / Direct Payment / Self-Funded mix.
- **`visits.Status="Missed"` does not mean "did not occur."** Rows with `Status="Missed"` routinely have non-zero `DurationMins`, a populated `ActualStart`, and `Verified=TRUE` (e.g. `V0000001`: Missed, Duration=31, Verified=TRUE; `V0000006`: PlannedStart 11:45 / ActualStart 11:55 / Duration=60). "Missed" here means SLA breach, not no-show. The `Missed` boolean column duplicates `Status`. Roadmap item QW4 adds a sibling `MissType` column with values `None` / `Late` / `NoShow`; until then, do not author a "true no-show rate" measure that filters `Status="Missed"`.
- **`rqia_inspections.OutcomeRating="Good"` is the wrong vocabulary register.** RQIA NI reports compliance using `Compliant` / `Substantially Compliant` / `Moving Towards Compliance` / `Not Compliant` against numbered NI Domiciliary Care Agencies Minimum Standards. The current 3-row table also has no inspector role, registered manager, registered provider, Standards referenced, or announced/unannounced split. Roadmap item C3 enriches the schema; until then, the Compliance & Quality dashboard narrative should not be taken at face value.
- **`kpi_metrics.csv` has 4 of 5 `CurrentValue` cells empty.** Only KPI004 (Client Satisfaction) is populated. The headline "On-Time % (5 min)" tile on the Executive KPI dashboard renders as `--`. It is currently unclear whether the dashboard reads from this CSV or computes tiles directly via DAX — roadmap item C4 reconciles this before assuming the table is dead.
- **`aurora.care` email domain on staff is load-bearing for the RLS demo** — don't normalise/change it.
- **The `.pbix` is binary and ~1.1 MB.** Don't try to edit it as text. If asked about model changes, work from the screenshots (`aurora_relationship_pbi.png`, `aurora_tables_pbi.png`, `aurora_measure_example_*.png`) or ask the user to open Power BI Desktop.

## Working in this repo

- Edits will almost always be to the CSVs (regenerating/cleaning synthetic data) or to documentation. There is no code to run.
- If the user asks to "add a measure" or "fix a dashboard," that's a Power BI Desktop task on the `.pbix` — Claude can't do it directly; offer to describe the DAX or Power Query M and have the user paste it in. Target file: `docs/measures/<theme>.md` (per the `dax-and-m-author` subagent).
- Keep the NI/NHSCT flavour intact in any generated data. The realism rules are codified in **NI domain rules** below.
- After any CSV regeneration, follow the **.pbix refresh-check protocol** below before declaring the change done.

## NI domain rules (what "credible" looks like)

These are the realism conventions a NI care-sector reviewer would check first. Several are violated in the current data (see Gotchas); these are the **target** rules.

- **Postcodes** — `BT` area + district digits + space + inward code ending `digit+letter+letter` (e.g. `BT53 7AB`). Area number must match the town:
  - BT36–BT40 — East Antrim (Carrickfergus BT38, Larne BT40, Greenisland/Whitehead/Newtownabbey side)
  - BT41–BT44 — Antrim / Ballymena (Antrim BT41, Ballymena BT42–BT44; BT44 also covers Glens of Antrim)
  - BT45–BT46, BT79–BT80 — Mid Ulster (Magherafelt BT45, Maghera BT46, Cookstown BT80)
  - BT51–BT57 — Causeway (Coleraine BT51/BT52, Ballymoney BT53, Ballycastle/Moyle/Rathlin BT54, Portstewart BT55, Portrush BT56, Bushmills BT57)
- **Phone numbers** — landlines `028 XXXX XXXX` or `028 XXX XXXX`. No `07` mobiles in fields that should be landlines.
- **Localities** — only `Antrim/Ballymena`, `Causeway`, `Mid Ulster`, `East Antrim` (the NHSCT footprint). Town must sit inside its claimed locality.
- **RQIA vocabulary** — four-tier compliance scale: `Compliant` / `Substantially Compliant` / `Moving Towards Compliance` / `Not Compliant`. Reference NI Domiciliary Care Agencies Minimum Standards by number. Distinguish announced vs unannounced. Do **not** use CQC (England) terminology (`CQC`, `CCG`, `ICB`, `Good`/`Outstanding`/`Requires Improvement`/`Inadequate`).
- **Trust references** — `CommissionerTrust=NHSCT` only in this dataset. Other NI Trusts (BHSCT, SHSCT, SEHSCT, WHSCT) shouldn't appear unless deliberately modelling cross-Trust care.
- **Staff email domain** — `@aurora.care`. Load-bearing for the Power BI Row-Level Security demo; don't normalise.

## .pbix refresh-check protocol

Whenever any CSV under `aurora_ni_nhsct_dataset/` changes, refresh the `.pbix` and spot-check before declaring the change done. Claude cannot do this — the `.pbix` is binary and lives outside Claude's edit scope.

Standard checklist per CSV batch:

1. Open `aurora_ni_nhsct_dataset/aurora_nhsct.pbix` in Power BI Desktop.
2. **Home → Refresh All.** Watch for query errors. The most common cause is a date column whose format changed — fix the affected query's Power Query `Changed Type` / `Source` step (set `Locale = "en-GB"` or change the source format to ISO).
3. Walk every dashboard page (Executive KPI, Operations, Runs & Rotas, Workforce, Finance, Compliance & Quality) and confirm:
   - No visual shows an error icon.
   - Slicers aren't orphaned (their pre-selected values still exist in the data).
   - Headline KPI tiles render values, not `--` or blanks.
   - For changes to a date column: spot-check a **specific known recent visit** (by VisitID or date+ClientID) appears on its expected day in the visit-by-week chart — not just that the chart renders.
4. If anything broke, fix the Power Query step or restore the previous CSV before continuing to the next batch.

After **all** roadmap batches land, do one full smoke-test pass clicking through every dashboard page and every slicer before declaring the work done.
