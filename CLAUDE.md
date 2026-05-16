# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A **portfolio/demo analytics project**, not an application. There is no build, lint, or test pipeline — the repo is a bundle of synthetic data and BI artefacts demonstrating a domiciliary care analytics platform.

Three layers:

1. **`aurora_ni_nhsct_dataset/`** — 16 CSVs that act as the source of truth, plus `aurora_nhsct.pbix` (the published Power BI model).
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

`audits.csv` is sparse (8 rows); `rqia_inspections.csv` has 3 rows — these are dimension/reference tables, not facts. (`kpi_metrics.csv` was removed in B4 after `dashboard-spec-reader` confirmed it was isolated in the model with no measure dependencies; the headline KPI tiles compute via DAX from fact tables instead.)

## Gotchas that will bite you

- **CSV dates are ISO `YYYY-MM-DD`; visit times are HH:MM strings.** Every date column across all CSVs is ISO since B3 (38,859 cells normalised across 9 files). Two things still worth knowing:
  - `visits.PlannedStart` and `visits.ActualStart` are `HH:MM` time strings stored as text (not dates) — measure DAX still parses them with `LEFT(...,2)*60 + MID(...,4,2)` (see `aurora_measure_example_1.png`).
  - `care_packages.EndDate` is blank on every active package (all 300 currently); `complaints.ResolvedDate` is blank for 27 Open / In Review complaints. Legitimate empties, not errors.

  Power Query steps that specified `Locale = "en-GB"` for DD/MM parsing still work (ISO 8601 is unambiguous and accepted by every locale), but the locale parameter is no longer required for date parsing. If any step uses `Date.FromText` with a literal `"d/M/yyyy"` format string, update to `"yyyy-MM-dd"` or drop the format argument. The `aurora_pq_editor.png` screenshot may now be stale; consider re-capturing after the B3 refresh-check.
- **`trust_payments.csv` has 6 trailing empty columns** in the header (`...Notes,,,,,,`). Real columns end at `Notes`. Any new Power Query against it needs to drop these or it'll widen the table.
- **Use `visits.MissType` for honest no-show analysis, not `Status="Missed"`.** The `Status` column has three values (Completed / Missed / Cancelled) and packs multiple semantics into one: `Status="Missed"` mostly means **SLA breach with a visit still made** (e.g. `V0000001`: Duration=31, ActualStart populated) rather than no-show. The `MissType` column (added in B2, four values) is the canonical disambiguator:
  - `None` — Status=Completed (13,973 rows)
  - `Late` — Status=Missed AND DurationMins>0 (12 rows, no `Reason`)
  - `NoShow` — Status=Missed AND DurationMins=0 (94 rows, `Reason` populated, ActualStart blank)
  - `Cancelled` — Status=Cancelled (144 rows, `Reason` populated, ActualStart blank, planned non-occurrence)

  The `Missed` boolean column duplicates `Status` and is retained for backward compatibility.
- **`rqia_inspections` carries two vocabularies — use `ComplianceStatement`, not `OutcomeRating`.** B4/C3 added the schema RQIA-NI actually uses: `RegisteredProvider`, `RegisteredManager`, `LeadInspector`, `InspectionType` (Announced / Unannounced), `CareStandardsAssessed` (NI Domiciliary Care Agencies Minimum Standards numbers), and `ComplianceStatement` (four-tier RQIA scale: `Compliant` / `Substantially Compliant` / `Moving Towards Compliance` / `Not Compliant`). The legacy `OutcomeRating` column still reads `Good` on all 3 rows (CQC-style vocabulary) and `ComplianceScore` carries a numeric % (not standard RQIA output) — both retained for backward compatibility with the existing Compliance & Quality dashboard tile. Polish item P3 will re-point that tile onto `ComplianceStatement`. New measures and any honest RQIA narrative should reference `ComplianceStatement`. **Caveat**: the specific `CareStandardsAssessed` numbers (4, 6, 7, 11, 12) are plausible but not independently verified against the DHSSPS NI Domiciliary Care Agencies Minimum Standards document.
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
  - BT36–BT40 — East Antrim (Carrickfergus BT38, Larne BT40, Greenisland/Whitehead). Newtownabbey (BT36/BT37) sits on the NHSCT/BHSCT boundary and is deliberately excluded from this dataset's clients (see commit fd40824 / B1).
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
2. **Home → Refresh All.** Watch for query errors. If a date column fails to parse, simplify the affected query's Power Query `Changed Type` step (CSVs are all ISO `YYYY-MM-DD` since B3; no locale parameter required).
3. Walk every dashboard page (Executive KPI, Operations, Runs & Rotas, Workforce, Finance, Compliance & Quality) and confirm:
   - No visual shows an error icon.
   - Slicers aren't orphaned (their pre-selected values still exist in the data).
   - Headline KPI tiles render values, not `--` or blanks.
   - For changes to a date column: spot-check a **specific known recent visit** (by VisitID or date+ClientID) appears on its expected day in the visit-by-week chart — not just that the chart renders.
4. If anything broke, fix the Power Query step or restore the previous CSV before continuing to the next batch.

After **all** roadmap batches land, do one full smoke-test pass clicking through every dashboard page and every slicer before declaring the work done.
