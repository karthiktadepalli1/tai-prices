# CLAUDE.md - Project Context

## Overview

This project estimates how transformative AI could reduce US consumer prices. It combines occupation-level AI exposure scores (Eloundou et al. 2023) with BEA input-output tables to compute sector-level price reductions and propagate them through supply chains via the Leontief inverse.

## How to Run

```bash
pip3 install pandas openpyxl numpy matplotlib
python3 src/analysis.py      # runs full pipeline, writes output/tables/
python3 src/visualize.py     # generates output/figures/
```

All data files are included in the repository. See `README.md` for original source links.

## Repository Layout

```
analysis/
├── src/
│   ├── analysis.py              # Main 8-step pipeline (~850 lines)
│   └── visualize.py             # 3 figures
├── data/
│   ├── raw/
│   │   ├── occ_level.csv        # AI exposure scores (in git)
│   │   ├── bea_io/              # BEA IO tables + PCE bridge
│   │   ├── employment_matrix/   # BLS employment matrix
│   │   └── cpi_weights/         # BLS CPI data (in git)
│   └── processed/
│       └── crosswalks/          # Manual overrides + per-run audit CSVs
├── output/
│   ├── tables/
│   │   ├── sector_price_reductions.csv  # 71 sectors with price reductions
│   │   └── cpi_summary.csv             # Aggregate results
│   └── figures/                         # PNG visualizations
├── AGENTS.md          # Short agent operating guide
├── CLAUDE.md          # This file
├── README.md          # Setup and data download instructions
└── assumptions.md     # Full methodology (A1-A6)
```

## Pipeline Architecture (src/analysis.py)

The pipeline runs as a single script with these logical steps:

1. **Load AI exposure** — `occ_level.csv`, column `dv_rating_gamma` (GPT-4 gamma scores)
2. **Load BLS employment matrix** — 832 SOC x 419 NAICS from `employment_matrix/matrix.xlsx`
3. **Build NAICS->BEA crosswalk** — deterministic prefix matching + manual overrides from `crosswalks/naics_to_bea_manual_overrides.csv`
4. **Compute sector AI exposure** — employment-weighted average exposure per BEA sector
5. **Parse BEA value-added/gross-output** — GDP-by-industry tables with name/context matching + manual overrides from `crosswalks/gdp_name_context_overrides.csv`
6. **Compute direct cost reductions** — `direct_reduction = exposure * labor_share`
7. **Load Leontief inverse + PCE bridge** — total requirements matrix (71x71) and PCE consumption weights from `bea_io/pce_bridge/PCEBridge_Summary.xlsx`
8. **Aggregate** — PCE-weighted (primary) and GO-weighted (secondary) aggregates

## Key Constants

| Constant | Value | Purpose |
|----------|-------|---------|
| `WHOLESALE_SECTORS` | ["42"] | PCE margin mapping |
| `RETAIL_SECTORS` | ["441", "445", "452", "4A0"] | PCE margin mapping |
| `TRANSPORT_MARGIN_SECTORS` | ["481"..."487OS"] | PCE margin mapping |

## Core Model

```
direct_reduction_j = ai_exposure_j * labor_share_j
total_reduction = L^T @ direct_reduction   (Leontief propagation)
```

For consumer-facing aggregation, producer-price reductions are converted to purchaser-price reductions using PCE bridge margin shares (transport, wholesale, retail).

## Consumption Weighting (PCE)

Primary aggregation uses **BEA PCE Bridge Table** purchasers' values (2024 vintage, 58/71 sectors with positive PCE, 81.7% coverage). This weights sectors by how much households actually spend on each, rather than by gross output.

- PCE bridge file: `data/raw/bea_io/pce_bridge/PCEBridge_Summary.xlsx`, sheet `2024`
- Excluded codes: "Other" (rest-of-world adjustment), "Used" (secondhand goods)
- GO-weighted aggregate is retained as a secondary comparison

## Crosswalk System

Manual overrides and audit artifacts live in `data/processed/crosswalks/`:

**Input files (checked into git, require human review):**
- `naics_to_bea_manual_overrides.csv` — BLS NAICS -> BEA for ambiguous codes
- `gdp_name_context_overrides.csv` — BEA GDP row disambiguation

**Generated each run (overwritten):**
- `bls_naics_to_bea_resolution_audit.csv` — full NAICS mapping trace
- `bls_naics_to_bea_unresolved.csv` — codes that couldn't be mapped
- `gdp_name_mapping_audit.csv` — GO/VA row mapping diagnostics

## When Modifying the Pipeline

1. If methodology changes: update `assumptions.md`
2. If output changes: re-run `src/analysis.py` then `src/visualize.py`
3. If crosswalk logic changes: check audit CSVs for `PENDING_REVIEW` rows
4. Prefer minimal edits — don't refactor surrounding code
5. Keep classification/concordance logic stable unless explicitly requested
