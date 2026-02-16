"""
Estimate the effect of transformative AI on US consumer prices.

Pipeline:
1. Load AI exposure scores (Eloundou et al.)
2. Load BLS employment matrix (occupation × industry)
3. Build deterministic BLS NAICS -> BEA mapping with auditable overrides
4. Compute sector-level AI exposure (employment-weighted)
5. Parse BEA value-added/gross-output with deterministic name/context rules
6. Compute direct cost reductions
7. Apply Leontief inverse for total price effects
8. Aggregate results with auditable weighting schemes
"""

from pathlib import Path
import re
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "raw"
OUT = ROOT / "output"
CROSSWALK_DIR = ROOT / "data" / "processed" / "crosswalks"
YEAR = 2024
WHOLESALE_SECTORS = ["42"]
RETAIL_SECTORS = ["441", "445", "452", "4A0"]
TRANSPORT_MARGIN_SECTORS = ["481", "482", "483", "484", "485", "486", "487OS"]

OUT_TABLES = OUT / "tables"
OUT_FIGURES = OUT / "figures"
for directory in [OUT_TABLES, OUT_FIGURES, CROSSWALK_DIR]:
    directory.mkdir(parents=True, exist_ok=True)


def normalize_text(value):
    """Normalize text for deterministic key-based matching."""
    if pd.isna(value):
        return ""
    text = str(value).strip().lower()
    text = re.sub(r"\\[0-9]+\\", "", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def parse_year_column(raw_df, target_year, year_header_row=7):
    year_row = raw_df.iloc[year_header_row]
    year_cols = {
        int(float(v)): i
        for i, v in enumerate(year_row)
        if pd.notna(v) and str(v).replace(".0", "").isdigit()
    }
    return year_cols.get(target_year, year_cols.get(target_year - 1))


def expand_naics_token(token):
    """
    Expand simple NAICS ranges such as 11111-2 -> [11111, 11112].

    For unsupported range forms, return the token as-is.
    """
    token = str(token).strip().replace(" ", "")
    if not token or token.lower() in {"nan", "n.a.", "na"}:
        return []

    if "-" not in token:
        return [token]

    left, right = token.split("-", 1)
    if left.isdigit() and right.isdigit() and len(right) <= len(left):
        start = int(left)
        end = int(left[: len(left) - len(right)] + right)
        if end >= start and (end - start) <= 200:
            width = len(left)
            return [str(i).zfill(width) for i in range(start, end + 1)]

    return [token]


def parse_naics_concordance(path):
    """Parse BEA NAICS concordance into explicit (bea_sector, naics_code) rows."""
    conc_raw = pd.read_excel(path, header=None)

    records = []
    current_summary = None
    for idx, row in conc_raw.iterrows():
        if idx < 4:
            continue

        val_summary = str(row.iloc[1]).strip() if pd.notna(row.iloc[1]) else None
        val_naics = str(row.iloc[6]).strip() if pd.notna(row.iloc[6]) else None

        if val_summary and val_summary != "nan" and val_summary != "Summary":
            current_summary = val_summary

        if (
            val_naics
            and val_naics != "nan"
            and val_naics != "Related 2017 NAICS Codes"
            and current_summary
        ):
            for token in val_naics.split(","):
                for expanded in expand_naics_token(token):
                    records.append({"bea_sector": current_summary, "naics_code": expanded})

    return pd.DataFrame(records).drop_duplicates().reset_index(drop=True)


def load_naics_overrides(path):
    if not path.exists():
        return {}
    overrides_df = pd.read_csv(path, dtype={"naics_code": str, "bea_sector": str})
    overrides_df = overrides_df.dropna(subset=["naics_code", "bea_sector"])
    return dict(zip(overrides_df["naics_code"].str.strip(), overrides_df["bea_sector"].str.strip()))


def lookup_naics_candidates(naics_code, concordance):
    """Return candidate sectors and method metadata for a NAICS code."""
    code = str(naics_code).strip()

    exact = sorted(concordance.loc[concordance["naics_code"] == code, "bea_sector"].unique())
    if exact:
        return exact, "exact"

    for length in range(len(code) - 1, 1, -1):
        prefix = code[:length]
        pref = concordance[concordance["naics_code"].str.startswith(prefix)]
        candidates = sorted(pref["bea_sector"].unique())
        if candidates:
            return candidates, f"prefix:{prefix}"

    digits_only = re.sub(r"[^0-9]", "", code)
    if digits_only and digits_only != code:
        exact_digits = sorted(
            concordance.loc[concordance["naics_code"] == digits_only, "bea_sector"].unique()
        )
        if exact_digits:
            return exact_digits, "exact_digits"

        for length in range(len(digits_only) - 1, 1, -1):
            prefix = digits_only[:length]
            pref = concordance[concordance["naics_code"].str.startswith(prefix)]
            candidates = sorted(pref["bea_sector"].unique())
            if candidates:
                return candidates, f"prefix_digits:{prefix}"

    return [], "no_match"


def resolve_naics_code(naics_code, concordance, manual_overrides):
    code = str(naics_code).strip()

    if code in manual_overrides:
        mapped = manual_overrides[code]
        candidates, basis = lookup_naics_candidates(code, concordance)
        return mapped, "manual_override", basis, candidates

    candidates, basis = lookup_naics_candidates(code, concordance)
    if len(candidates) == 1:
        return candidates[0], f"{basis}_unique", basis, candidates

    if len(candidates) > 1:
        return None, f"{basis}_ambiguous", basis, candidates

    return None, "unresolved", basis, candidates


def load_gdp_context_overrides(path):
    if not path.exists():
        return pd.DataFrame(columns=["table", "label", "parent_label", "bea_sector"])

    overrides = pd.read_csv(path, dtype=str).fillna("")
    overrides["table_norm"] = overrides["table"].str.strip().str.upper()
    overrides["label_norm"] = overrides["label"].map(normalize_text)
    overrides["parent_norm"] = overrides["parent_label"].map(normalize_text)
    return overrides


def lookup_gdp_override(table_name, label, parent_context, overrides_df):
    if overrides_df.empty:
        return None

    table_norm = table_name.strip().upper()
    label_norm = normalize_text(label)
    parent_norm = normalize_text(parent_context)

    exact_parent = overrides_df[
        (overrides_df["table_norm"] == table_norm)
        & (overrides_df["label_norm"] == label_norm)
        & (overrides_df["parent_norm"] == parent_norm)
    ]
    if not exact_parent.empty:
        return exact_parent.iloc[0]["bea_sector"].strip()

    blank_parent = overrides_df[
        (overrides_df["table_norm"] == table_norm)
        & (overrides_df["label_norm"] == label_norm)
        & (overrides_df["parent_norm"] == "")
    ]
    if not blank_parent.empty:
        return blank_parent.iloc[0]["bea_sector"].strip()

    return None


def map_gdp_label_to_bea(table_name, label, parent_context, leontief_name_to_code, overrides_df):
    label_norm = normalize_text(label)

    if label_norm in leontief_name_to_code:
        return leontief_name_to_code[label_norm], "exact_name"

    override = lookup_gdp_override(table_name, label, parent_context, overrides_df)
    if override:
        return override, "context_override"

    return None, "unmapped"


# ============================================================
# STEP 1: Load AI exposure scores
# ============================================================
print("=" * 60)
print("STEP 1: Loading AI exposure scores")
print("=" * 60)

exposure = pd.read_csv(BASE / "occ_level.csv")
exposure = exposure[["O*NET-SOC Code", "Title", "dv_rating_gamma"]].rename(
    columns={"O*NET-SOC Code": "onet_soc", "dv_rating_gamma": "ai_exposure"}
)
exposure["soc_6digit"] = exposure["onet_soc"].str[:7]
exposure_by_soc = exposure.groupby("soc_6digit", as_index=False)["ai_exposure"].mean()

print(f"  Loaded {len(exposure)} O*NET occupations -> {len(exposure_by_soc)} unique SOC codes")
print(f"  Mean exposure: {exposure_by_soc['ai_exposure'].mean():.3f}")
print(f"  Median exposure: {exposure_by_soc['ai_exposure'].median():.3f}")

# ============================================================
# STEP 2: Load BLS employment matrix
# ============================================================
print("\n" + "=" * 60)
print("STEP 2: Loading BLS employment matrix")
print("=" * 60)

matrix = pd.read_excel(BASE / "employment_matrix" / "matrix.xlsx", sheet_name="Matrix")
matrix_detail = matrix[
    (matrix["Occupation type"] == "Line item") & (~matrix["Industry code"].str.startswith("TE"))
].copy()

matrix_detail["soc_6digit"] = matrix_detail["Occupation code"].str.strip()
matrix_detail["naics_code"] = matrix_detail["Industry code"].str.strip()
matrix_detail["industry_title"] = matrix_detail["Industry title"].astype(str).str.strip()
matrix_detail["employment"] = pd.to_numeric(matrix_detail["2024 Employment"], errors="coerce")
matrix_detail = matrix_detail.dropna(subset=["employment"])

print(f"  Loaded {len(matrix_detail)} occupation x industry cells")
print(
    f"  {matrix_detail['soc_6digit'].nunique()} occupations x "
    f"{matrix_detail['naics_code'].nunique()} industries"
)

# ============================================================
# STEP 3: Build NAICS -> BEA concordance
# ============================================================
print("\n" + "=" * 60)
print("STEP 3: Building NAICS -> BEA concordance")
print("=" * 60)

naics_to_bea = parse_naics_concordance(
    BASE / "bea_io" / "BEA-Industry-and-Commodity-Codes-and-NAICS-Concordance.xlsx"
)
manual_naics_overrides = load_naics_overrides(
    CROSSWALK_DIR / "naics_to_bea_manual_overrides.csv"
)

print(f"  Parsed {len(naics_to_bea)} concordance rows")
print(f"  Covering {naics_to_bea['bea_sector'].nunique()} BEA summary sectors")
print(f"  Loaded {len(manual_naics_overrides)} manual NAICS overrides")

# ============================================================
# STEP 4: Resolve BLS industries -> BEA sectors
# ============================================================
print("\n" + "=" * 60)
print("STEP 4: Resolving BLS industries -> BEA sectors")
print("=" * 60)

naics_stats = matrix_detail.groupby("naics_code", as_index=False).agg(
    employment=("employment", "sum"),
    industry_title=("industry_title", "first"),
)

mapping_records = []
industry_mapping = {}

for code in sorted(matrix_detail["naics_code"].dropna().unique()):
    mapped, method, basis, candidates = resolve_naics_code(code, naics_to_bea, manual_naics_overrides)
    if mapped:
        industry_mapping[code] = mapped

    mapping_records.append(
        {
            "naics_code": code,
            "mapped_bea_sector": mapped,
            "resolution_method": method,
            "candidate_lookup_basis": basis,
            "candidate_bea_sectors": "|".join(candidates),
            "candidate_count": len(candidates),
        }
    )

mapping_audit = pd.DataFrame(mapping_records).merge(naics_stats, on="naics_code", how="left")
mapping_audit = mapping_audit.sort_values(["employment", "naics_code"], ascending=[False, True])
mapping_audit.to_csv(CROSSWALK_DIR / "bls_naics_to_bea_resolution_audit.csv", index=False)

unresolved = mapping_audit[mapping_audit["mapped_bea_sector"].isna()].copy()
unresolved.to_csv(CROSSWALK_DIR / "bls_naics_to_bea_unresolved.csv", index=False)

matrix_detail["bea_sector"] = matrix_detail["naics_code"].map(industry_mapping)
matched = matrix_detail.dropna(subset=["bea_sector"])

manual_count = (mapping_audit["resolution_method"] == "manual_override").sum()
ambiguous_unresolved = mapping_audit["resolution_method"].str.contains("ambiguous", na=False).sum()

print(f"  Matched {len(matched)}/{len(matrix_detail)} employment cells ({100*len(matched)/len(matrix_detail):.1f}%)")
print(f"  Covering {matched['bea_sector'].nunique()} BEA sectors")
print(f"  Manual overrides used: {manual_count}")
print(f"  Ambiguous unresolved NAICS codes: {ambiguous_unresolved}")

unmatched_emp = matrix_detail[matrix_detail["bea_sector"].isna()]["employment"].sum()
total_emp = matrix_detail["employment"].sum()
print(f"  Employment coverage: {100*(1-unmatched_emp/total_emp):.1f}%")

# ============================================================
# STEP 5: Compute sector-level AI exposure
# ============================================================
print("\n" + "=" * 60)
print("STEP 5: Computing sector-level AI exposure")
print("=" * 60)

merged = matched.merge(exposure_by_soc, on="soc_6digit", how="left")
merged_with_exposure = merged.dropna(subset=["ai_exposure"])

print(f"  Matched {len(merged_with_exposure)}/{len(matched)} cells with exposure scores")

sector_exposure = (
    merged_with_exposure.groupby("bea_sector")
    .apply(lambda x: np.average(x["ai_exposure"], weights=x["employment"]))
    .reset_index(name="ai_exposure")
)

sector_employment = (
    merged_with_exposure.groupby("bea_sector")["employment"]
    .sum()
    .reset_index(name="sector_employment")
)

print(f"  Computed exposure for {len(sector_exposure)} BEA sectors")
print(f"  Total employment in matched sectors: {sector_employment['sector_employment'].sum():,.0f}")

# ============================================================
# STEP 6: Load Leontief inverse matrix
# ============================================================
print("\n" + "=" * 60)
print("STEP 6: Loading Leontief inverse matrix")
print("=" * 60)

leontief_raw = pd.read_excel(
    BASE / "bea_io" / "total_requirements" / "IxI_TR_Summary.xlsx",
    sheet_name=str(YEAR),
    header=None,
)
industry_codes = [str(v).strip() for v in leontief_raw.iloc[5, 2:].values if pd.notna(v)]
industry_names = [str(v).strip() for v in leontief_raw.iloc[6, 2:].values if pd.notna(v)]

n_industries = len(industry_codes)
L_matrix = leontief_raw.iloc[7 : 7 + n_industries, 2 : 2 + n_industries].values.astype(float)
L = pd.DataFrame(L_matrix, index=industry_codes, columns=industry_codes)

leontief_names = dict(zip(industry_codes, industry_names))
leontief_name_to_code = {normalize_text(name): code for code, name in leontief_names.items()}

print(f"  Loaded {n_industries} x {n_industries} Leontief inverse matrix")

# ============================================================
# STEP 7: Deterministic VA/GO parsing and labor shares
# ============================================================
print("\n" + "=" * 60)
print("STEP 7: Computing deterministic labor shares by BEA sector")
print("=" * 60)

gdp_context_overrides = load_gdp_context_overrides(CROSSWALK_DIR / "gdp_name_context_overrides.csv")

mapping_audit_rows = []

def record_gdp_audit(table_name, row_idx, label, parent_context, bea_sector, method, value):
    mapping_audit_rows.append(
        {
            "table": table_name,
            "row_index": row_idx,
            "label": label,
            "parent_context": parent_context,
            "normalized_label": normalize_text(label),
            "mapped_bea_sector": bea_sector,
            "mapping_method": method,
            "value": value,
        }
    )


def parse_go_by_sector():
    go_raw = pd.read_excel(BASE / "bea_io" / "gdp_by_industry" / "GrossOutput.xlsx", sheet_name="TGO105-A", header=None)
    year_col = parse_year_column(go_raw, YEAR)

    records = []
    parent_context = None

    for idx in range(8, len(go_raw)):
        label = str(go_raw.iloc[idx, 1]).strip() if pd.notna(go_raw.iloc[idx, 1]) else ""
        if not label or label == "nan":
            continue

        if normalize_text(label).startswith("addenda"):
            break

        value = pd.to_numeric(pd.Series([go_raw.iloc[idx, year_col]]), errors="coerce").iloc[0]

        if label in {"Government", "Federal", "State and local"}:
            parent_context = label
            record_gdp_audit("GO", idx + 1, label, parent_context, None, "context_marker", value)
            continue

        # Reset context once we leave government subtree.
        gov_children = {"general government", "national defense", "nondefense", "government enterprises"}
        if parent_context and normalize_text(label) not in gov_children:
            parent_context = None

        bea_sector, method = map_gdp_label_to_bea(
            "GO", label, parent_context, leontief_name_to_code, gdp_context_overrides
        )
        record_gdp_audit("GO", idx + 1, label, parent_context, bea_sector, method, value)

        if bea_sector and pd.notna(value):
            records.append({"bea_sector": bea_sector, "gross_output": float(value)})

    go_df = pd.DataFrame(records)
    return go_df


def parse_va_compensation_by_sector():
    va_raw = pd.read_excel(BASE / "bea_io" / "gdp_by_industry" / "ValueAdded.xlsx", sheet_name="TVA113-A", header=None)
    year_col = parse_year_column(va_raw, YEAR)

    records = []
    parent_context = None
    current_sector = None

    for idx in range(8, len(va_raw)):
        label = str(va_raw.iloc[idx, 1]).strip() if pd.notna(va_raw.iloc[idx, 1]) else ""
        if not label or label == "nan":
            continue

        label_norm = normalize_text(label)
        value = pd.to_numeric(pd.Series([va_raw.iloc[idx, year_col]]), errors="coerce").iloc[0]

        if label_norm.startswith("addenda"):
            break

        if label in {"Government", "Federal", "State and local"}:
            parent_context = label
            current_sector = None
            record_gdp_audit("VA", idx + 1, label, parent_context, None, "context_marker", value)
            continue

        if "compensation of employees" in label_norm:
            record_gdp_audit("VA", idx + 1, label, parent_context, current_sector, "value_row", value)
            if current_sector and pd.notna(value):
                records.append({"bea_sector": current_sector, "compensation": float(value)})
            continue

        if "taxes on production and imports" in label_norm or "gross operating surplus" in label_norm:
            record_gdp_audit("VA", idx + 1, label, parent_context, None, "value_row_non_compensation", value)
            continue

        gov_children = {"general government", "national defense", "nondefense", "government enterprises"}
        if parent_context and label_norm not in gov_children:
            parent_context = None

        bea_sector, method = map_gdp_label_to_bea(
            "VA", label, parent_context, leontief_name_to_code, gdp_context_overrides
        )
        current_sector = bea_sector
        record_gdp_audit("VA", idx + 1, label, parent_context, bea_sector, method, value)

    va_df = pd.DataFrame(records)
    return va_df


go_mapped = parse_go_by_sector()
va_mapped = parse_va_compensation_by_sector()

pd.DataFrame(mapping_audit_rows).to_csv(CROSSWALK_DIR / "gdp_name_mapping_audit.csv", index=False)

go_by_sector = go_mapped.groupby("bea_sector", as_index=False)["gross_output"].sum()
va_by_sector = va_mapped.groupby("bea_sector", as_index=False)["compensation"].sum()

labor_shares = va_by_sector.merge(go_by_sector, on="bea_sector", how="inner")
labor_shares["labor_share"] = labor_shares["compensation"] / labor_shares["gross_output"]

invalid_labor = labor_shares[~labor_shares["labor_share"].between(0, 1)].copy()
if not invalid_labor.empty:
    invalid_labor.to_csv(CROSSWALK_DIR / "labor_share_invalid_rows.csv", index=False)

labor_shares = labor_shares[labor_shares["labor_share"].between(0, 1)]

print(f"  GO sectors with mapped output: {go_by_sector['bea_sector'].nunique()}")
print(f"  VA sectors with mapped compensation: {va_by_sector['bea_sector'].nunique()}")
print(f"  Valid labor-share sectors: {labor_shares['bea_sector'].nunique()}")
print(f"  Mean labor share: {labor_shares['labor_share'].mean():.3f}")
print(f"  Median labor share: {labor_shares['labor_share'].median():.3f}")

# ============================================================
# STEP 7.5: Load PCE consumption weights
# ============================================================
print("\n" + "=" * 60)
print("STEP 7.5: Loading PCE consumption weights")
print("=" * 60)

pce_raw = pd.read_excel(BASE / "bea_io" / "pce_bridge" / "PCEBridge_Summary.xlsx", sheet_name="2024", skiprows=3)
pce_raw.columns = [
    "nipa_line", "pce_category", "commodity_code", "commodity_desc",
    "producers_value", "transport_costs", "wholesale", "retail",
    "purchasers_value", "year"
]

# Clean: drop header row, missing values, special categories
pce_clean = pce_raw[pce_raw["commodity_code"] != "Commodity Code"].copy()
pce_clean = pce_clean.dropna(subset=["commodity_code", "purchasers_value"])
pce_clean["commodity_code"] = pce_clean["commodity_code"].astype(str).str.strip()
for col in ["producers_value", "transport_costs", "wholesale", "retail", "purchasers_value"]:
    pce_clean[col] = pd.to_numeric(pce_clean[col], errors="coerce").fillna(0.0)

# Exclude non-sector codes: "Other" (ROW adjustment), "Used" (resale, not production)
pce_clean = pce_clean[~pce_clean["commodity_code"].isin(["Other", "Used"])]

# Aggregate by commodity code (BEA sector) including producer + margin decomposition.
pce_by_sector = (
    pce_clean.groupby("commodity_code", as_index=False)[
        ["producers_value", "transport_costs", "wholesale", "retail", "purchasers_value"]
    ]
    .sum()
    .rename(columns={"commodity_code": "bea_sector", "purchasers_value": "pce_millions"})
)
pce_by_sector["producer_share"] = np.where(
    pce_by_sector["pce_millions"] > 0,
    pce_by_sector["producers_value"] / pce_by_sector["pce_millions"],
    0.0,
)
pce_by_sector["transport_margin_share"] = np.where(
    pce_by_sector["pce_millions"] > 0,
    pce_by_sector["transport_costs"] / pce_by_sector["pce_millions"],
    0.0,
)
pce_by_sector["wholesale_margin_share"] = np.where(
    pce_by_sector["pce_millions"] > 0,
    pce_by_sector["wholesale"] / pce_by_sector["pce_millions"],
    0.0,
)
pce_by_sector["retail_margin_share"] = np.where(
    pce_by_sector["pce_millions"] > 0,
    pce_by_sector["retail"] / pce_by_sector["pce_millions"],
    0.0,
)

print(f"  BEA sectors with PCE: {len(pce_by_sector)}")
print(f"  Total PCE: ${pce_by_sector['pce_millions'].sum():,.0f}M")
print(
    "  PCE decomposition: "
    f"producers={pce_by_sector['producers_value'].sum()/pce_by_sector['pce_millions'].sum():.1%}, "
    f"transport={pce_by_sector['transport_costs'].sum()/pce_by_sector['pce_millions'].sum():.1%}, "
    f"wholesale={pce_by_sector['wholesale'].sum()/pce_by_sector['pce_millions'].sum():.1%}, "
    f"retail={pce_by_sector['retail'].sum()/pce_by_sector['pce_millions'].sum():.1%}"
)
print(f"  Top 5 PCE sectors:")
for _, row in pce_by_sector.nlargest(5, "pce_millions").iterrows():
    pct = row["pce_millions"] / pce_by_sector["pce_millions"].sum() * 100
    print(f"    {row['bea_sector']}: ${row['pce_millions']:,.0f}M ({pct:.1f}%)")

# ============================================================
# STEP 8: Build sector frame and direct reductions
# ============================================================
print("\n" + "=" * 60)
print("STEP 8: Computing direct cost reductions")
print("=" * 60)

sector_frame = pd.DataFrame(index=L.index)
sector_frame.index.name = "bea_sector"

sector_frame["industry_name"] = sector_frame.index.map(leontief_names)
sector_frame["ai_exposure"] = sector_exposure.set_index("bea_sector")["ai_exposure"].reindex(sector_frame.index)
sector_frame["labor_share"] = labor_shares.set_index("bea_sector")["labor_share"].reindex(sector_frame.index)
sector_frame["gross_output_millions"] = go_by_sector.set_index("bea_sector")["gross_output"].reindex(sector_frame.index)
sector_frame["pce_millions"] = pce_by_sector.set_index("bea_sector")["pce_millions"].reindex(sector_frame.index).fillna(0.0)
sector_frame["pce_producers_millions"] = pce_by_sector.set_index("bea_sector")["producers_value"].reindex(sector_frame.index).fillna(0.0)
sector_frame["pce_transport_margin_millions"] = pce_by_sector.set_index("bea_sector")["transport_costs"].reindex(sector_frame.index).fillna(0.0)
sector_frame["pce_wholesale_margin_millions"] = pce_by_sector.set_index("bea_sector")["wholesale"].reindex(sector_frame.index).fillna(0.0)
sector_frame["pce_retail_margin_millions"] = pce_by_sector.set_index("bea_sector")["retail"].reindex(sector_frame.index).fillna(0.0)
sector_frame["producer_share"] = pce_by_sector.set_index("bea_sector")["producer_share"].reindex(sector_frame.index).fillna(0.0)
sector_frame["transport_margin_share"] = pce_by_sector.set_index("bea_sector")["transport_margin_share"].reindex(sector_frame.index).fillna(0.0)
sector_frame["wholesale_margin_share"] = pce_by_sector.set_index("bea_sector")["wholesale_margin_share"].reindex(sector_frame.index).fillna(0.0)
sector_frame["retail_margin_share"] = pce_by_sector.set_index("bea_sector")["retail_margin_share"].reindex(sector_frame.index).fillna(0.0)
total_pce = sector_frame["pce_millions"].sum()
sector_frame["pce_weight"] = sector_frame["pce_millions"] / total_pce if total_pce > 0 else 0.0
sector_frame["has_direct_inputs"] = sector_frame["ai_exposure"].notna() & sector_frame["labor_share"].notna()
sector_frame["direct_reduction"] = (
    sector_frame["ai_exposure"].fillna(0.0) * sector_frame["labor_share"].fillna(0.0)
)

print(f"  Sectors with direct inputs (exposure + labor share): {int(sector_frame['has_direct_inputs'].sum())}/{len(sector_frame)}")
print(f"  Sectors with GO weights: {int(sector_frame['gross_output_millions'].notna().sum())}/{len(sector_frame)}")

# ============================================================
# STEP 9: Apply Leontief inverse
# ============================================================
print("\n" + "=" * 60)
print("STEP 9: Applying Leontief inverse (supply chain propagation)")
print("=" * 60)

c = sector_frame["direct_reduction"].reindex(L.index).fillna(0.0)
total_reduction = L.T @ c

results_df = pd.DataFrame(
    {"direct_reduction": c, "total_reduction": total_reduction},
    index=L.index,
)
results_df.index.name = "bea_sector"
results_df["industry_name"] = results_df.index.map(leontief_names)

# Convert producer-price sector reductions to purchaser-price commodity reductions
# using commodity-specific producer/margin shares from the PCE bridge.
retail_weight_basis = sector_frame["gross_output_millions"].reindex(RETAIL_SECTORS).fillna(0.0)
if retail_weight_basis.sum() <= 0:
    raise ValueError("Retail sector GO weights are missing; cannot compute retail margin reductions.")
retail_margin_weights = retail_weight_basis / retail_weight_basis.sum()

transport_weight_basis = sector_frame["gross_output_millions"].reindex(TRANSPORT_MARGIN_SECTORS).fillna(0.0)
if transport_weight_basis.sum() <= 0:
    raise ValueError("Transport sector GO weights are missing; cannot compute transport margin reductions.")
transport_margin_weights = transport_weight_basis / transport_weight_basis.sum()

wholesale_margin_reduction = results_df.loc[WHOLESALE_SECTORS, "total_reduction"].mean()
retail_margin_reduction = (results_df.loc[RETAIL_SECTORS, "total_reduction"] * retail_margin_weights).sum()
transport_margin_reduction = (
    results_df.loc[TRANSPORT_MARGIN_SECTORS, "total_reduction"] * transport_margin_weights
).sum()

producer_component = sector_frame["producer_share"] * results_df["total_reduction"]
transport_component = sector_frame["transport_margin_share"] * transport_margin_reduction
wholesale_component = sector_frame["wholesale_margin_share"] * wholesale_margin_reduction
retail_component = sector_frame["retail_margin_share"] * retail_margin_reduction

results_df["purchasers_reduction"] = producer_component + transport_component + wholesale_component + retail_component

print(f"  Computed total price reductions for {len(results_df)} sectors")

# ============================================================
# STEP 10: Aggregate effects (auditable weighting schemes)
# ============================================================
print("\n" + "=" * 60)
print("STEP 10: Aggregating effects")
print("=" * 60)

# Primary weights: PCE consumption weights
pce_weights_raw = sector_frame["pce_millions"].reindex(L.index).fillna(0.0)
pce_total = pce_weights_raw.sum()
if pce_total <= 0:
    raise ValueError("PCE weights are missing; cannot compute aggregate metrics.")

pce_weights = pce_weights_raw / pce_total
pce_coverage = (pce_weights > 0).sum() / len(pce_weights)

# Secondary weights: Gross output weights for comparison
go_weights_raw = sector_frame["gross_output_millions"].reindex(L.index).fillna(0.0)
go_weights = go_weights_raw / go_weights_raw.sum() if go_weights_raw.sum() > 0 else 0.0

print(
    f"  PCE weight coverage: {pce_coverage:.1%} ({int((pce_weights > 0).sum())}/{len(pce_weights)} sectors)"
)
print(f"  Total PCE: ${pce_total:,.0f}M")

# PCE-weighted direct effect uses producer-price direct reductions.
agg_direct_pce = (pce_weights * results_df["direct_reduction"]).sum()
# PCE-weighted total effect uses purchasers-price reductions (producer + margins).
agg_total_pce = (pce_weights * results_df["purchasers_reduction"]).sum()
amp_pce = agg_total_pce / agg_direct_pce if agg_direct_pce > 0 else np.nan

# GO-weighted (comparison)
agg_direct_go = (go_weights * results_df["direct_reduction"]).sum()
agg_total_go = (go_weights * results_df["total_reduction"]).sum()
amp_go = agg_total_go / agg_direct_go if agg_direct_go > 0 else np.nan

print(f"\n  PCE-weighted:  Total={agg_total_pce:.1%}  Direct={agg_direct_pce:.1%}  Amp={amp_pce:.2f}x")
print(f"  GO-weighted:   Total={agg_total_go:.1%}  Direct={agg_direct_go:.1%}  Amp={amp_go:.2f}x")

summary = pd.DataFrame([
    {
        "aggregate_direct_reduction": agg_direct_pce,
        "aggregate_total_reduction": agg_total_pce,
        "amplification_factor": amp_pce,
        "aggregate_direct_reduction_pce_weighted": agg_direct_pce,
        "aggregate_total_reduction_pce_weighted": agg_total_pce,
        "amplification_factor_pce_weighted": amp_pce,
        "pce_weight_coverage": pce_coverage,
        "aggregate_direct_reduction_go_weighted": agg_direct_go,
        "aggregate_total_reduction_go_weighted": agg_total_go,
        "amplification_factor_go_weighted": amp_go,
    }
])

# ============================================================
# STEP 11: Save results
# ============================================================
print("\n" + "=" * 60)
print("STEP 11: Saving results")
print("=" * 60)

output = results_df.copy()
output["ai_exposure"] = sector_frame["ai_exposure"]
output["labor_share"] = sector_frame["labor_share"]
output["gross_output_millions"] = sector_frame["gross_output_millions"]
output["pce_millions"] = sector_frame["pce_millions"]
output["pce_weight"] = sector_frame["pce_weight"]
output["pce_producers_millions"] = sector_frame["pce_producers_millions"]
output["pce_transport_margin_millions"] = sector_frame["pce_transport_margin_millions"]
output["pce_wholesale_margin_millions"] = sector_frame["pce_wholesale_margin_millions"]
output["pce_retail_margin_millions"] = sector_frame["pce_retail_margin_millions"]
output["producer_share"] = sector_frame["producer_share"]
output["transport_margin_share"] = sector_frame["transport_margin_share"]
output["wholesale_margin_share"] = sector_frame["wholesale_margin_share"]
output["retail_margin_share"] = sector_frame["retail_margin_share"]
output["has_direct_inputs"] = sector_frame["has_direct_inputs"].astype(bool)

ordered_cols = [
    "industry_name",
    "ai_exposure",
    "labor_share",
    "gross_output_millions",
    "pce_millions",
    "pce_weight",
    "pce_producers_millions",
    "pce_transport_margin_millions",
    "pce_wholesale_margin_millions",
    "pce_retail_margin_millions",
    "producer_share",
    "transport_margin_share",
    "wholesale_margin_share",
    "retail_margin_share",
    "has_direct_inputs",
    "direct_reduction",
    "total_reduction",
    "purchasers_reduction",
]

output = output[ordered_cols]
output.to_csv(OUT_TABLES / "sector_price_reductions.csv")
summary.to_csv(OUT_TABLES / "cpi_summary.csv", index=False)

print(f"  Saved sector-level results to {OUT_TABLES / 'sector_price_reductions.csv'}")
print(f"  Saved summary results to {OUT_TABLES / 'cpi_summary.csv'}")
print(f"  Saved mapping audits to {CROSSWALK_DIR}")

print("\n" + "=" * 60)
print("DONE")
print("=" * 60)
