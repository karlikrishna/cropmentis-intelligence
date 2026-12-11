
from pathlib import Path
import numpy as np
import pandas as pd

# --------------------------------------------------
# INPUTS AND SETTINGS
# --------------------------------------------------

input_file = Path(
    "outputs/reports/parcel_ndvi_comparison/"
    "kaukuntla_parcel_ndvi_comparison.csv"
)

output_folder = Path(
    "outputs/reports/parcel_ndvi_quality_control"
)
output_folder.mkdir(parents=True, exist_ok=True)

# Provisional screening threshold, not a scientific standard.
MIN_COVERAGE_PCT = 70.0

# --------------------------------------------------
# LOAD ORIGINAL REPORT
# --------------------------------------------------

print("Loading parcel NDVI comparison...")

df = pd.read_csv(input_file)

required = [
    "area_hectares",
    "dec_valid_pixels",
    "dec_valid_coverage_pct",
    "dec_mean_ndvi",
    "feb_valid_pixels",
    "feb_valid_coverage_pct",
    "feb_mean_ndvi",
    "mean_ndvi_change",
    "vegetation_signal_status"
]

missing = [column for column in required if column not in df.columns]

if missing:
    raise ValueError(f"Missing required columns: {missing}")

print("Total geometries:", len(df))

# Convert numeric columns safely.
numeric_columns = [
    "area_hectares",
    "dec_valid_pixels",
    "dec_valid_coverage_pct",
    "dec_mean_ndvi",
    "feb_valid_pixels",
    "feb_valid_coverage_pct",
    "feb_mean_ndvi",
    "mean_ndvi_change"
]

for column in numeric_columns:
    df[column] = pd.to_numeric(df[column], errors="coerce")

# --------------------------------------------------
# COVERAGE QUALITY FLAGS
# --------------------------------------------------

df["dec_coverage_pass"] = (
    df["dec_valid_coverage_pct"] >= MIN_COVERAGE_PCT
)

df["feb_coverage_pass"] = (
    df["feb_valid_coverage_pct"] >= MIN_COVERAGE_PCT
)

df["paired_coverage_pass"] = (
    df["dec_coverage_pass"]
    & df["feb_coverage_pass"]
)

def quality_status(row):
    if row["paired_coverage_pass"]:
        return "Pass - both dates"

    if row["dec_coverage_pass"]:
        return "Partial - December only"

    if row["feb_coverage_pass"]:
        return "Partial - February only"

    return "Review - neither date"

df["quality_control_status"] = df.apply(
    quality_status,
    axis=1
)

# --------------------------------------------------
# RESTRICT COMPARISON TO PAIRED-QUALITY PARCELS
# --------------------------------------------------

eligible = df[
    df["paired_coverage_pass"]
    & df["dec_mean_ndvi"].notna()
    & df["feb_mean_ndvi"].notna()
].copy()

eligible["quality_controlled_ndvi_change"] = (
    eligible["feb_mean_ndvi"]
    - eligible["dec_mean_ndvi"]
)

# --------------------------------------------------
# SUMMARY STATISTICS
# --------------------------------------------------

def weighted_mean(values, weights):
    valid = (
        values.notna()
        & weights.notna()
        & (weights > 0)
    )

    if not valid.any():
        return np.nan

    return float(
        np.average(
            values[valid],
            weights=weights[valid]
        )
    )

summary_rows = []

for date_label in ["dec", "feb"]:
    mean_col = f"{date_label}_mean_ndvi"
    pixels_col = f"{date_label}_valid_pixels"
    coverage_col = f"{date_label}_valid_coverage_pct"

    # Pixel-weighted mean across eligible geometries.
    pixel_weighted = weighted_mean(
        eligible[mean_col],
        eligible[pixels_col]
    )

    # Approximate observed-area-weighted mean.
    observed_area_weights = (
        eligible["area_hectares"]
        * eligible[coverage_col] / 100
    )

    area_weighted = weighted_mean(
        eligible[mean_col],
        observed_area_weights
    )

    summary_rows.append({
        "observation": (
            "13 December 2025"
            if date_label == "dec"
            else "4 February 2026"
        ),
        "eligible_geometries": len(eligible),
        "pixel_weighted_mean_ndvi": pixel_weighted,
        "observed_area_weighted_mean_ndvi": area_weighted
    })

summary = pd.DataFrame(summary_rows)

# Status counts among eligible geometries only.
status_summary = (
    eligible["vegetation_signal_status"]
    .value_counts()
    .rename_axis("Vegetation signal status")
    .reset_index(name="Geometry count")
)

# Coverage distribution.
coverage_summary = pd.DataFrame([
    {
        "date": "13 December 2025",
        "minimum_coverage_pct": df["dec_valid_coverage_pct"].min(),
        "median_coverage_pct": df["dec_valid_coverage_pct"].median(),
        "maximum_coverage_pct": df["dec_valid_coverage_pct"].max(),
        "passed_threshold": int(df["dec_coverage_pass"].sum())
    },
    {
        "date": "4 February 2026",
        "minimum_coverage_pct": df["feb_valid_coverage_pct"].min(),
        "median_coverage_pct": df["feb_valid_coverage_pct"].median(),
        "maximum_coverage_pct": df["feb_valid_coverage_pct"].max(),
        "passed_threshold": int(df["feb_coverage_pass"].sum())
    }
])

# --------------------------------------------------
# EXPORT REPORTS
# --------------------------------------------------

csv_file = output_folder / "kaukuntla_ndvi_quality_control.csv"
excel_file = output_folder / "kaukuntla_ndvi_quality_control.xlsx"

df.to_csv(csv_file, index=False)

with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
    df.to_excel(
        writer,
        sheet_name="All Geometries",
        index=False
    )

    eligible.to_excel(
        writer,
        sheet_name="Qualified Comparison",
        index=False
    )

    summary.to_excel(
        writer,
        sheet_name="Weighted Summary",
        index=False
    )

    status_summary.to_excel(
        writer,
        sheet_name="Qualified Status",
        index=False
    )

    coverage_summary.to_excel(
        writer,
        sheet_name="Coverage Summary",
        index=False
    )

# --------------------------------------------------
# PRINT RESULTS
# --------------------------------------------------

print("\n===================================")
print("NDVI QUALITY CONTROL COMPLETE")
print("===================================")

print("Total geometries:", len(df))
print("Threshold:", MIN_COVERAGE_PCT, "%")

print("\nQuality-control status:")
print(df["quality_control_status"].value_counts())

print(
    "\nGeometries eligible for paired comparison:",
    len(eligible)
)

print("\nQualified vegetation signal status:")
print(status_summary.to_string(index=False))

print("\nWeighted summary:")
print(summary.to_string(index=False))

print("\nCoverage summary:")
print(coverage_summary.to_string(index=False))

print("\nCSV:", csv_file)
print("Excel:", excel_file)
