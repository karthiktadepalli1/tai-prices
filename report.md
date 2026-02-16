# Report: Estimating the Effect of AI on US Consumer Prices

## Summary

This analysis estimates that transformative AI could reduce US consumer prices by **27.6%** on a PCE-weighted basis. Supply chain propagation amplifies direct labor-cost savings by a factor of **1.89x**, meaning nearly half of the total effect comes from indirect cost reductions flowing through input-output linkages.

The most affected sectors are those with high AI task exposure and high labor shares: computer systems design (64.8%), management of companies (61.5%), and securities & investments (57.5%). The least affected sectors are capital- or resource-intensive industries with low labor shares, such as housing (3.8%), oil and gas extraction (17.9%), and petroleum products (15.3%).

## Data Sources

The analysis draws on four main data sources:

**AI exposure scores.** Occupation-level AI exposure comes from Eloundou et al. (2023), "GPTs are GPTs." We use the GPT-4 gamma (γ) scores (`dv_rating_gamma`), which measure the broadest definition of AI exposure: the fraction of an occupation's tasks where AI with tools could reduce completion time by at least 50% without quality loss. The dataset covers 923 O*NET occupations.

**Employment matrix.** The BLS National Employment Matrix (2024 vintage) provides employment counts for 832 SOC occupation codes across 419 NAICS industries. This matrix is used to compute employment-weighted average AI exposure for each industry.

**Input-output tables.** The BEA Input-Output Accounts (2024 vintage, Summary level) provide the 71x71 Leontief inverse (total requirements matrix), which captures how cost reductions in one sector propagate through supply chains to all downstream sectors. The BEA also provides the PCE Bridge Table, which maps sector-level output to personal consumption expenditure categories with margin breakdowns.

**Value added and gross output.** BEA GDP-by-Industry tables (2024 vintage) provide compensation of employees and gross output by industry, used to compute labor shares.

## Analysis Pipeline

The pipeline proceeds in eight steps:

### Step 1: Compute sector-level AI exposure

O*NET occupation-level exposure scores are mapped to 6-digit SOC codes, then linked to NAICS industries via the BLS employment matrix. For each BEA sector, AI exposure is the employment-weighted average of constituent occupation exposures:

$$\text{exposure}_j = \frac{\sum_i \text{employment}_{ij} \times \gamma_i}{\sum_i \text{employment}_{ij}}$$

where $\gamma_i$ is the AI exposure score for occupation $i$ and $\text{employment}_{ij}$ is employment of occupation $i$ in sector $j$.

### Step 2: Compute labor shares

Labor share for each sector is the ratio of employee compensation to gross output:

$$\text{labor\_share}_j = \frac{\text{compensation}_j}{\text{gross\_output}_j}$$

Both values come from BEA GDP-by-Industry tables. Labor shares range from under 1% (housing) to over 64% (warehousing and storage).

### Step 3: Compute direct cost reductions

The direct cost reduction in each sector equals the fraction of labor costs that AI can replace:

$$\text{direct\_reduction}_j = \text{exposure}_j \times \text{labor\_share}_j$$

This assumes that each exposed task represents a proportional share of labor cost, and that all cost savings pass through fully to prices (competitive markets).

### Step 4: Propagate through supply chains

The Leontief inverse $L$ captures total (direct + indirect) input requirements. The total price reduction vector is:

$$\text{total\_reduction} = L^T \times \text{direct\_reduction}$$

This means that even sectors with low direct AI exposure benefit from cheaper inputs sourced from highly exposed upstream sectors.

### Step 5: Convert to purchaser prices

Producer-price reductions are converted to purchaser-price reductions using the PCE Bridge Table's margin decomposition. Each commodity's purchaser price is a weighted sum of its producer price and transport, wholesale, and retail margins:

$$\text{purchasers\_reduction}_j = s^{\text{prod}}_j \cdot r_j + s^{\text{trans}}_j \cdot r^{\text{trans}} + s^{\text{wh}}_j \cdot r^{\text{wh}} + s^{\text{ret}}_j \cdot r^{\text{ret}}$$

where $s$ values are margin shares and $r$ values are the relevant sector reductions. Margin sector reductions are computed as gross-output-weighted composites across their constituent BEA sectors.

### Step 6: Aggregate to consumer price index

The primary aggregate uses PCE consumption weights (how much households spend on each commodity). A secondary gross-output-weighted aggregate is computed for comparison.

## Results

### Aggregate effects

| Metric | PCE-weighted | GO-weighted |
|--------|-------------|-------------|
| Direct reduction | 14.6% | 15.0% |
| Total reduction (with supply chains) | 27.6% | 28.3% |
| Amplification factor | 1.89x | 1.88x |

PCE weight coverage is 81.7% (58 of 71 sectors have positive personal consumption expenditure).

### Top 10 sectors by total price reduction

| Sector | AI Exposure | Labor Share | Direct | Total |
|--------|------------|-------------|--------|-------|
| Computer systems design | 91.9% | 60.6% | 55.7% | 64.8% |
| Management of companies | 87.7% | 56.3% | 49.3% | 61.5% |
| Securities & investments | 94.2% | 39.1% | 36.8% | 57.5% |
| Misc. professional services | 82.9% | 42.8% | 35.5% | 46.6% |
| Educational services | 64.4% | 54.1% | 34.8% | 45.1% |
| Insurance carriers | 94.2% | 25.4% | 23.9% | 44.8% |
| Computer & electronic products | 76.5% | 45.4% | 34.7% | 44.1% |
| Funds & trusts | 91.5% | 2.6% | 2.3% | 43.5% |
| Social assistance | 53.4% | 57.8% | 30.9% | 41.9% |
| Ambulatory health care | 61.4% | 50.2% | 30.8% | 41.9% |

The high total reduction for Funds & trusts (43.5%) despite very low direct reduction (2.3%) illustrates the power of supply chain propagation: this sector purchases heavily from highly exposed financial services.

### Largest consumer-facing sectors

Among sectors with large PCE weights, the most impactful are:

| Sector | PCE Weight | Purchasers' Reduction |
|--------|-----------|----------------------|
| Housing | 16.0% | 3.8% |
| Ambulatory health care | 8.1% | 41.9% |
| Hospitals | 7.9% | 41.3% |
| Food & beverage products | 7.8% | 25.5% |
| Food services & drinking places | 6.0% | 24.5% |
| Other services | 4.8% | 30.5% |

Health care sectors combine substantial AI exposure with high labor shares, making them among the largest contributors to the aggregate price reduction.

### Least affected sectors

| Sector | Total Reduction | Reason |
|--------|----------------|--------|
| Housing | 3.8% | Extremely low labor share (0.9%) |
| Federal government (nondefense) | 10.7% | No direct AI exposure matched |
| State & local general government | 11.4% | No direct AI exposure matched |
| Federal government (defense) | 13.6% | No direct AI exposure matched |
| Petroleum & coal products | 15.3% | Very low labor share (3.5%) |

Government sectors lack direct exposure matches because government occupations do not appear in the BLS employment matrix used for the crosswalk. Their total reductions come entirely from supply chain effects.

## Figures

Three figures are generated:

1. **`top20_sectors.png`** — Horizontal bar chart showing the top 20 sectors by total price reduction, with direct and supply-chain components distinguished.
2. **`aggregate_waterfall.png`** — Waterfall chart showing the contribution of each sector to the aggregate consumer price reduction, with direct and indirect components stacked.
3. **`exposure_vs_laborshare.png`** — Scatter plot of AI exposure vs. labor share, with bubble size proportional to sector gross output and color indicating total price reduction.

## Key Assumptions and Limitations

1. **Exposure is not displacement.** High AI exposure means tasks *can* be done by AI, not that they *will* be. Actual adoption depends on cost, regulation, and organizational factors.

2. **No physical automation.** The exposure scores (Eloundou et al.) only capture cognitive and digital tasks. Physical tasks in construction, manufacturing assembly, and agriculture are assumed unexposed.

3. **Full cost pass-through.** We assume competitive markets where all cost reductions pass through to consumer prices. In practice, market power may allow firms to capture some savings as higher markups.

4. **Static analysis.** The model compares prices before and after full AI adoption with no transition dynamics, demand shifts, wage adjustments, or capital reallocation.

5. **Zero AI compute cost.** The model assumes AI compute costs are negligible relative to the labor costs they replace. If AI compute costs are significant, actual price reductions would be smaller.

6. **Crosswalk imprecision.** Mapping between O*NET occupations, SOC codes, NAICS industries, and BEA sectors involves judgment calls at each stage. Manual overrides are explicit and auditable but still subjective.

7. **PCE coverage.** Only 58 of 71 BEA sectors have positive personal consumption expenditure (81.7% coverage by PCE value). Sectors like wholesale trade, construction, and computer systems design are intermediate-goods-heavy and do not appear directly in consumer spending.
