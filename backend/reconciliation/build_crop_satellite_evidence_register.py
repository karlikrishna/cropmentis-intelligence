
from pathlib import Path
import pandas as pd

# --------------------------------------------------
# INPUTS
# --------------------------------------------------

INPUT_FILE = Path(
    "outputs/reports/cropmentis_master_register/"
    "cropmentis_master_subdivision_register.csv"
)

OUTPUT_FOLDER = Path(
    "outputs/reports/crop_satellite_evidence"
)
OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# LOAD MASTER REGISTER
# --------------------------------------------------

print("Loading Cropmentis master register...")

df = pd.read_csv(INPUT_FILE, dtype=str)

required_columns = [
    "source_row_id",
    "parent_survey_key",
    "subdivision_key",
    "CropName",
    "CropType",
    "CropVarietyName",
    "crop_record_status",
    "gis_reconciliation_status",
    "satellite_link_status",
    "satellite_dec_mean_ndvi",
    "satellite_feb_mean_ndvi",
    "satellite_mean_ndvi_change",
    "satellite_dec_coverage_pct",
    "satellite_feb_coverage_pct"
]

missing = [
    column for column in required_columns
    if column not in df.columns
]

if missing:
    raise ValueError(f"Missing columns: {missing}")

print("Workbook records:", len(df))


# --------------------------------------------------
# NORMALIZE NUMERIC FIELDS
# --------------------------------------------------

numeric_fields = [
    "satellite_dec_mean_ndvi",
    "satellite_feb_mean_ndvi",
    "satellite_mean_ndvi_change",
    "satellite_dec_coverage_pct",
    "satellite_feb_coverage_pct",
    "SurveyExtent",
    "CropSown_Acres",
    "CropSown_Guntas"
]

for column in numeric_fields:
    if column in df.columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )


# --------------------------------------------------
# CLASSIFY EVIDENCE AVAILABILITY
# --------------------------------------------------

def evidence_status(row):

    parent = row.get("parent_survey_key")

    if pd.isna(parent) or str(parent).strip() in ["", "nan"]:
        return "Missing parent survey reference"

    gis_status = str(
        row.get("gis_reconciliation_status", "")
    )

    satellite_status = str(
        row.get("satellite_link_status", "")
    )

    crop_status = str(
        row.get("crop_record_status", "")
    )

    if "Multiple GIS" in gis_status:
        return "GIS geometry review required"

    if "No GIS" in gis_status:
        return "No GIS parent match"

    if "No satellite" in satellite_status:
        return "Satellite assessment unavailable"

    if "review" in satellite_status.lower():
        return "Satellite geometry review required"

    if crop_status == "Crop identity missing":
        return "Crop identity missing - field verification"

    if crop_status == "Crop recorded":
        return "Crop record and satellite evidence available - review"

    return "Manual review required"


df["crop_satellite_evidence_status"] = df.apply(
    evidence_status,
    axis=1
)


# --------------------------------------------------
# SATELLITE EVIDENCE INTERPRETATION
# --------------------------------------------------

df["satellite_evidence_note"] = (
    "Parent-level NDVI only. NDVI does not independently "
    "identify crop species or confirm crop records."
)


# --------------------------------------------------
# CREATE PARENT-LEVEL REGISTER
# --------------------------------------------------

print("\nBuilding parent-level crop evidence register...")

def unique_values(series):
    values = {
        str(value).strip()
        for value in series
        if pd.notna(value) and str(value).strip()
    }
    return ", ".join(sorted(values))


parent_register = (
    df.groupby("parent_survey_key", dropna=False)
    .agg(
        workbook_record_count=("source_row_id", "count"),

        subdivision_count=("subdivision_key", "nunique"),

        subdivision_numbers=("subdivision_key", unique_values),

        recorded_crop_names=("CropName", unique_values),

        recorded_crop_types=("CropType", unique_values),

        recorded_crop_varieties=("CropVarietyName", unique_values),

        crop_recorded_rows=(
            "crop_record_status",
            lambda x: (x == "Crop recorded").sum()
        ),

        crop_missing_rows=(
            "crop_record_status",
            lambda x: (x == "Crop identity missing").sum()
        ),

        gis_status=("gis_reconciliation_status", "first"),

        gis_feature_count=("master_gis_feature_count", "first"),

        satellite_status=("satellite_link_status", "first"),

        december_ndvi=("satellite_dec_mean_ndvi", "first"),

        february_ndvi=("satellite_feb_mean_ndvi", "first"),

        ndvi_change=("satellite_mean_ndvi_change", "first"),

        december_coverage_pct=(
            "satellite_dec_coverage_pct", "first"
        ),

        february_coverage_pct=(
            "satellite_feb_coverage_pct", "first"
        )
    )
    .reset_index()
)


# --------------------------------------------------
# PARENT-LEVEL REVIEW CLASSIFICATION
# --------------------------------------------------

def parent_review_status(row):

    if row["gis_status"] == "No GIS match":
        return "GIS reconciliation required"

    if "Multiple GIS" in str(row["gis_status"]):
        return "Duplicate GIS geometry review"

    if "No satellite" in str(row["satellite_status"]):
        return "Satellite assessment pending"

    if row["crop_missing_rows"] > 0:
        return "Government crop record verification required"

    return "Crop and satellite evidence available - review required"


parent_register["parent_review_status"] = (
    parent_register.apply(
        parent_review_status,
        axis=1
    )
)

parent_register["interpretation_note"] = (
    "Satellite evidence belongs to the parent geometry. "
    "It must not be interpreted as subdivision-level crop confirmation."
)


# --------------------------------------------------
# EXCEPTION REGISTER
# --------------------------------------------------

exceptions = df[
    df["crop_satellite_evidence_status"] !=
    "Crop record and satellite evidence available - review"
].copy()


# --------------------------------------------------
# EXPORT
# --------------------------------------------------

csv_file = (
    OUTPUT_FOLDER /
    "cropmentis_crop_satellite_subdivision_register.csv"
)

excel_file = (
    OUTPUT_FOLDER /
    "cropmentis_crop_satellite_evidence_register.xlsx"
)

df.to_csv(csv_file, index=False)

with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:

    df.to_excel(
        writer,
        sheet_name="Subdivision Evidence",
        index=False
    )

    parent_register.to_excel(
        writer,
        sheet_name="Parent Crop Intelligence",
        index=False
    )

    exceptions.to_excel(
        writer,
        sheet_name="Verification Queue",
        index=False
    )


# --------------------------------------------------
# AUDIT SUMMARY
# --------------------------------------------------

print("\n============================================")
print("CROPMENTIS CROP-SATELLITE REGISTER COMPLETE")
print("============================================")

print("Subdivision records:", len(df))
print("Unique parent references:", len(parent_register))

print("\nSubdivision evidence status:")
print(
    df["crop_satellite_evidence_status"]
    .value_counts()
    .to_string()
)

print("\nParent review status:")
print(
    parent_register["parent_review_status"]
    .value_counts()
    .to_string()
)

print("\nRecords with crop identity:", 
      int((df["crop_record_status"] == "Crop recorded").sum()))

print("Records with missing crop identity:",
      int((df["crop_record_status"] == "Crop identity missing").sum()))

print("\nCSV:", csv_file)
print("Excel:", excel_file)

print("\nREGISTER GENERATION FINISHED")
