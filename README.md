# Aurora Domiciliary Care — NI / NHSCT Analytics Demo

A portfolio/demo analytics project for a fictional Northern Irish domiciliary care provider, modelled on the Northern Health & Social Care Trust (NHSCT) footprint. No build, lint, or test pipeline — this repo is a bundle of synthetic data and BI artefacts demonstrating what a care-sector analytics platform looks like end-to-end.

Case study: [paulmartinmcneill.com/projects/aurora-nhs-transformation](https://paulmartinmcneill.com/projects/aurora-nhs-transformation/). The same fictional provider runs the [Aurora care management app](https://paulmartinmcneill.com/projects/ai-social-healthcare-platform/) (live vitals monitoring and an explainable admission-risk model).

For repo-internal guidance and gotchas, see [`CLAUDE.md`](CLAUDE.md).

## What this is

- **A star-ish data model** centred on Visits (Electronic Call Monitoring telemetry, pay banding, weekend uplifts) joined to Clients, Staff, Runs, Care Packages, Remittance Returns, Trust Payments, Complaints, Incidents, RQIA Inspections, Audits.
- **A Power BI model** (`aurora_ni_nhsct_dataset/aurora_nhsct.pbix`) with six dashboard pages: Executive KPI, Operations, Runs & Rotas, Workforce, Finance, Compliance & Quality.
- **An inert Excel toolkit** (`Aurora_NI_Analyst_Toolkit.xlsx`) — the same data as static values plus charts, for non-Power-BI viewers. No formulas, no Power Query, no macros.
- **A screenshot folder** (`Screenshots/`) — rendered dashboards (desktop and mobile), the relationship diagram, the Power Query editor, and example measures. The readable spec for the binary `.pbix`.
- **Paste-ready DAX and M** under `docs/measures/`.

NI-specific realism conventions:
- NHSCT localities only: Antrim/Ballymena, Causeway, Mid Ulster, East Antrim.
- NI towns mapped to their real BT postcode areas; `028` phone numbers.
- RQIA inspection vocabulary (four-tier compliance scale: Compliant / Substantially Compliant / Moving Towards Compliance / Not Compliant).
- `@aurora.care` staff emails — load-bearing for the Power BI Row-Level Security demo.
- Names and addresses are synthetic; verified against public NI registers (see disclaimer below).

## Layout

```
.
├── aurora_ni_nhsct_dataset/        # 16 CSVs (source of truth) + aurora_nhsct.pbix
├── Aurora_NI_Analyst_Toolkit.xlsx  # inert Excel mirror, six tabs
├── Screenshots/                    # rendered dashboards & model views (PNG)
├── docs/measures/                  # paste-ready DAX and M, one file per theme
├── scripts/                        # one-off data regeneration scripts (seeded, reproducible)
├── .claude/agents/                 # subagent definitions for this project
├── CLAUDE.md                       # gotchas, NI domain rules, .pbix refresh-check protocol
└── README.md                       # this file
```

## How to view

- **Power BI Desktop**: open `aurora_ni_nhsct_dataset/aurora_nhsct.pbix`, Home → Refresh All. Dashboard pages are along the bottom tab strip.
- **Screenshots only**: browse `Screenshots/` — every dashboard page and mobile variant is rendered as PNG.
- **Excel**: open `Aurora_NI_Analyst_Toolkit.xlsx` for a static, formula-free presentation layer (six tabs: Overview_KPIs, Operations, Runs_Rotas, Workforce, Finance, Compliance).
- **CSVs directly**: load any file in `aurora_ni_nhsct_dataset/` into pandas / DuckDB / Excel. All dates are ISO `YYYY-MM-DD`; visit start/end times are `HH:MM` text strings.

## Synthetic data disclaimer

All client, staff, inspector, manager, and provider names in this repo are **synthetic**. Addresses, phone numbers, BT postcodes, and identifiers (ClientID, CareFirstID, PaymentReference, etc.) are fabricated. The fictional provider "Aurora Domiciliary Care Ltd" and the modelled NHSCT footprint are illustrative — no real patient, staff, or organisation data is included. Synthetic identities have been audited against public NI registers (RQIA inspector lists, Companies House NI, NHSCT directories) to avoid accidental collisions with real individuals.

This dataset is for **analytics demonstration purposes only** and is not derived from any real care record.
