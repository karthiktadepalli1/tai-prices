# Estimating the Effect of AI on US Consumer Prices

This project estimates how transformative AI could reduce US consumer prices by combining occupation-level AI exposure scores with sectoral input-output tables and supply chain propagation via the Leontief inverse.

For a detailed writeup of the analysis and results, see [`report.md`](report.md). For full methodological documentation, see [`assumptions.md`](assumptions.md).

## Key Results

- **PCE-weighted aggregate price reduction**: 27.6% (purchasers-price adjusted)
- **GO-weighted aggregate price reduction**: 28.3% (comparison)
- **Supply chain amplification**: 1.89x total vs direct effects
- **Most affected sectors**: Computer systems design (64.8%), Management of companies (61.5%), Securities & investments (57.5%)

## Running the Analysis

```bash
# Install dependencies
pip3 install pandas openpyxl numpy matplotlib

# Run analysis pipeline
python3 src/analysis.py

# Generate visualizations
python3 src/visualize.py
```

## Project Structure

```
tai-prices/
├── data/
│   ├── raw/                          # Downloaded source data
│   │   ├── occ_level.csv            # Eloundou et al. AI exposure scores (124KB)
│   │   ├── cpi_weights/             # BLS CPI data (64KB)
│   │   ├── bea_io/                  # BEA IO tables (33MB)
│   │   └── employment_matrix/       # BLS employment data (8MB)
│   └── processed/
│       └── crosswalks/              # Manual overrides + mapping audits
├── src/
│   ├── analysis.py                  # Main analysis pipeline
│   └── visualize.py                 # Generate figures
├── output/
│   ├── tables/
│   │   ├── sector_price_reductions.csv   # 71 sectors with price reductions
│   │   └── cpi_summary.csv               # Aggregate results
│   └── figures/
│       ├── top20_sectors.png
│       ├── aggregate_waterfall.png
│       └── exposure_vs_laborshare.png
├── assumptions.md                    # Full methodological documentation
├── report.md                         # Detailed analysis report
└── README.md                         # This file
```

## Data Sources

All data files are included in the repository. Original sources:

1. **BEA Input-Output Tables** (33MB)
   - Total Requirements (Leontief inverse): https://apps.bea.gov/iTable/ → Input-Output Data → Total Requirements → Summary level → 2024
   - GDP by Industry: https://www.bea.gov/data/gdp/gdp-industry → Download all tables → GdpByInd.zip
   - BEA-NAICS Concordance: https://www.bea.gov/industry/input-output-accounts-data

2. **BLS National Employment Matrix** (8MB)
   - Employment by occupation × industry: https://www.bls.gov/emp/data/occupational-data.htm → matrix.xlsx
   - O*NET-SOC crosswalk: nem-onet-to-soc-crosswalk.xlsx

3. **Eloundou et al. AI Exposure Scores** (124KB)
   - Direct download: https://raw.githubusercontent.com/openai/GPTs-are-GPTs/main/data/occ_level.csv

4. **BLS CPI Weights** (64KB)
   - Downloaded via browser from: https://www.bls.gov/cpi/tables/relative-importance/2024.htm

## Citation

- Eloundou, T., Manning, S., Mishkin, P., & Rock, D. (2023). GPTs are GPTs: An early look at the labor market impact potential of large language models. *arXiv preprint arXiv:2303.10130*.
- U.S. Bureau of Economic Analysis. (2024). Input-Output Accounts Data.
- U.S. Bureau of Labor Statistics. (2024). National Employment Matrix.
- U.S. Bureau of Labor Statistics. (2024). Consumer Price Index.

## License

This project is for research and educational purposes.
