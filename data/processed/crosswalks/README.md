# Crosswalk Review Files

This folder contains explicit crosswalk artifacts used by `src/analysis.py`.

## Subjective/manual files

- `naics_to_bea_manual_overrides.csv`
  - Explicit BEA sector assignments for BLS NAICS codes where concordance resolution is ambiguous.
  - These are manual policy choices and should be reviewed before publication.

- `gdp_name_context_overrides.csv`
  - Context-specific mappings for government rows in BEA GDP-by-industry tables where the label alone is ambiguous (for example, `Government enterprises`).

## Generated audit files (written each analysis run)

- `bls_naics_to_bea_resolution_audit.csv`
  - One row per BLS NAICS code with selected BEA sector, candidates, and resolution method.

- `bls_naics_to_bea_unresolved.csv`
  - NAICS codes that could not be resolved by rules/overrides.

- `gdp_name_mapping_audit.csv`
  - Row-level mapping audit for GO/VA parsing with table, label, context, chosen sector, and mapping method.

All `PENDING_REVIEW` rows should be reviewed by a human before treating results as final.
