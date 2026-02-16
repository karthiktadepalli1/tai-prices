# AGENTS.md - Codex/AI Agent Operating Guide

## Purpose
This repository estimates how transformative AI (near-AGI) could reduce US consumer prices using AI exposure, labor share, and supply-chain propagation.

## Project Snapshot
- Core model: `direct_reduction = ai_exposure * labor_share`
- Supply-chain propagation: Leontief inverse (`total_reduction = L^T @ direct_reduction`)

## Repository Layout
- `src/analysis.py`: end-to-end analysis pipeline
- `src/visualize.py`: chart generation
- `data/raw/`: input data 
- `output/tables/`: tabular outputs
- `output/figures/`: generated figures
- `assumptions.md`: assumptions and limitations
- `report.md`: methodological details and implementation notes
- `README.md`: user-facing run/setup instructions
- `CLAUDE.md`: detailed historical project context

## Data and Reproducibility
- Preserve reproducibility when changing methods:
  - Keep data vintages explicit
  - Update assumptions and report docs
  - Re-run outputs after pipeline changes

## How To Run
```bash
pip3 install pandas openpyxl numpy matplotlib
python3 src/analysis.py
python3 src/visualize.py
```

## Agent Change Rules
1. Prefer minimal, targeted edits.
2. Keep methodology assumptions explicit in docs.
3. If logic changes, update `assumptions.md` and `report.md`.
4. If pipeline output changes, regenerate `output/tables/*` and `output/figures/*`.
5. Avoid changing classification/concordance logic unless requested.

## Validation Checklist
After analysis changes, verify:
- High-exposure sectors remain plausible (information/finance/professional services)
- Low-exposure sectors remain plausible (mining/agriculture/construction)
- Labor-share ranges are plausible by sector type
- Total effects are greater than direct effects (Leontief amplification)
- Aggregate CPI effects remain in a defensible range for assumptions

## Key Files To Inspect First
1. `README.md`
2. `CLAUDE.md`
3. `src/analysis.py`
4. `assumptions.md`

## Notes
- Classification systems in use: O*NET-SOC, SOC, NAICS, BEA IO codes.
- Primary exposure column currently used: `dv_rating_gamma`.
- Units are generally fractional shares/rates, with gross output in millions of dollars.
