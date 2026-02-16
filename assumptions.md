# Assumptions and Methodology

## Overview

This project estimates how AI could reduce US consumer prices by combining occupation-level AI exposure scores with sectoral input-output tables.

## Core Model

For each sector j, the price reduction has two components:

**Direct cost reduction** = exposure_j × labor_share_j

where:
- `exposure_j` = employment-weighted average AI exposure across occupations in sector j
- `labor_share_j` = compensation of employees / gross output for sector j

**Total price reduction** (including supply chain effects) = L^T × c

where L is the Leontief inverse (total requirements matrix) and c is the vector of direct cost reductions.

## Assumptions

### A1: AI Exposure Measure
- **Source**: Eloundou et al. (2023) "GPTs are GPTs" — GPT-4 gamma (γ) exposure scores
- **Definition**: γ = E1 + E2 (combined direct LLM exposure + tool-enabled exposure). This is the broadest measure, appropriate for near-AGI.
- **Interpretation**: Fraction of an occupation's tasks where AI (with tools) could reduce completion time by ≥50% without quality loss.
- **Key choice**: We use GPT-4 ratings (`dv_rating_gamma`), not human ratings. We average across O*NET specializations within each 6-digit SOC code.

### A2: Exposure → Cost Reduction
- Each "exposed" task is a **labor task**. The fraction of exposed tasks equals the fraction of that occupation's labor cost that AI can replace.
- This means we are **agnostic about automation vs augmentation** — we only care about the unit cost reduction.

### A3: Full Cost Pass-Through
- Assume **competitive markets**: all cost reductions fully pass through to prices.
- This gives an **upper bound** on price reductions.
- In reality, markups may absorb some savings. A pass-through parameter < 1 would scale results proportionally.

### A4: Input-Output Propagation
- Use the **Leontief inverse** (total requirements matrix, Industry-by-Industry, Summary level) to capture direct + indirect effects through supply chains.
- A cost reduction in sector A reduces input costs for all sectors that buy from A.
- BEA publishes the Leontief inverse directly; we use the 2024 vintage.

### A5: Static Comparative Analysis
- **No dynamics**: we compare prices before and after full AI adoption, ignoring transition paths.
- **No general equilibrium effects**: no demand shifts, firm entry/exit, wage adjustments, or capital reallocation.
- **No physical tasks**: AI exposure scores only capture cognitive/digital tasks. Physical tasks (construction, manufacturing assembly) are assumed unexposed.

### A6: Consumption Weights
- Primary aggregation uses BEA **PCE bridge purchasers' values** by commodity code (58/71 sectors with positive PCE).
- To keep price bases consistent, we convert producer-price sector reductions into purchaser-price commodity reductions using each commodity's producer/transport/wholesale/retail shares from the PCE bridge table.
- Margin components are linked to BEA sectors as follows:
  - wholesale margins -> sector `42`
  - retail margins -> GO-weighted composite of `441`, `445`, `452`, `4A0`
  - transport margins -> GO-weighted composite of `481`, `482`, `483`, `484`, `485`, `486`, `487OS`
- We also report a **GO-weighted comparison aggregate** across all 71 sectors.

### A7: Crosswalk Resolution Policy
- We use deterministic NAICS and GDP-name matching rules.
- Where deterministic matching is ambiguous, we use explicit manual override tables stored in `data/processed/crosswalks/`.
- All mapping outcomes are written to reviewable audit files each run.

## Data Sources

| Dataset | Source | Year | Detail |
|---------|--------|------|--------|
| AI exposure scores | Eloundou et al. (2023), GitHub | 2023 | 923 O*NET occupations |
| Employment matrix | BLS National Employment Matrix | 2024 | 832 SOC × 419 NAICS industries |
| Leontief inverse | BEA IO Accounts, IxI Summary | 2024 | 71 × 71 sectors |
| Value added components | BEA GDP-by-Industry (TVA113) | 2024 | Compensation of employees by industry |
| Gross output | BEA GDP-by-Industry (TGO105) | 2024 | Gross output by industry |
| BEA-NAICS concordance | BEA | 2017 NAICS | Maps BEA codes to NAICS |
| O*NET-SOC crosswalk | BLS | 2024 | Maps O*NET codes to SOC |