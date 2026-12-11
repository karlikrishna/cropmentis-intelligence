
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

SOURCE = ROOT / "data/government_records/KOUKUNTLA_SURVEYWS_data(5).xlsx"
OUTPUT_DIR = ROOT / "outputs/reports"
OUTPUT = OUTPUT_DIR / "kaukuntla_missing_crop_audit.xlsx"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Read the original workbook without modifying it.
df = pd.read_excel(SOURCE, sheet_name="Sheet1")
df.insert(0, "Source_Row_Number", range(2, len(df) + 2))

def is_blank(value):
    if pd.isna(value):
        return True
    return str(value).strip().lower() in {
        "", "-", "nan", "none", "null", "n/a"
    }

def is_yes(value):
    if pd.isna(value):
        return False
    return str(value).strip().lower() in {
        "yes", "y", "true", "1"
    }

# Crop identity fields: these determine whether a crop is identifiable.
identity_fields = [
    "CropType",
    "CropName",
    "CropVarietyName"
]

# Validate that expected columns exist.
required = [
    "Current_Standing_Crop",
    "NoCrop",
    "BaseSurveyNo",
    "SurveyNo",
    "SurveyExtent",
    "Survey_Acres",
    "Survey_Guntas",
    *identity_fields
]

missing_columns = [c for c in required if c not in df.columns]

if missing_columns:
    raise ValueError(
        f"Missing expected workbook columns: {missing_columns}"
    )

# Identify missing fields.
current_standing_blank = df["Current_Standing_Crop"].apply(is_blank)

identity_missing = df[identity_fields].apply(
    lambda row: all(is_blank(value) for value in row),
    axis=1
)

explicit_no_crop = df["NoCrop"].apply(is_yes)

# Remove sensitive personal information from the report.
private_columns = [
    "FarmerName",
    "FatherName",
    "MobileNo",
    "PPBNO"
]

report = df.drop(
    columns=[c for c in private_columns if c in df.columns]
).copy()

# Create classifications without changing original source values.
report["Crop_Record_Audit_Status"] = "Crop information available"

report.loc[
    current_standing_blank,
    "Crop_Record_Audit_Status"
] = "Current standing crop field blank"

report.loc[
    identity_missing,
    "Crop_Record_Audit_Status"
] = "Crop identity missing"

report.loc[
    explicit_no_crop,
    "Crop_Record_Audit_Status"
] = "Explicitly marked NoCrop"

# Satellite assessment candidates:
# Missing crop identity, excluding explicit NoCrop declarations.
satellite_candidates = report[
    identity_missing & ~explicit_no_crop
].copy()

# Separate audit groups.
standing_crop_blank = report[current_standing_blank].copy()

crop_identity_missing = report[identity_missing].copy()

crop_information_available = report[
    ~identity_missing
].copy()

no_crop_records = report[
    explicit_no_crop
].copy()

# Summary metrics.
summary = pd.DataFrame([
    ["Total government workbook records", len(df)],
    ["Current_Standing_Crop blank", int(current_standing_blank.sum())],
    ["Crop identity missing", int(identity_missing.sum())],
    ["Explicitly marked NoCrop", int(explicit_no_crop.sum())],
    ["Satellite assessment candidates", len(satellite_candidates)],
    ["Crop identity available", int((~identity_missing).sum())],
], columns=["Metric", "Count"])

# Save audit workbook.
with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
    summary.to_excel(writer, sheet_name="Summary", index=False)

    standing_crop_blank.to_excel(
        writer, sheet_name="Standing_Crop_Blank", index=False
    )

    crop_identity_missing.to_excel(
        writer, sheet_name="Crop_Identity_Missing", index=False
    )

    satellite_candidates.to_excel(
        writer, sheet_name="Satellite_Candidates", index=False
    )

    no_crop_records.to_excel(
        writer, sheet_name="Explicit_NoCrop", index=False
    )

    crop_information_available.to_excel(
        writer, sheet_name="Crop_Info_Available", index=False
    )

print("\nKaukuntla crop-record audit completed.")
print("----------------------------------------")
print(summary.to_string(index=False))
print(f"\nReport saved to: {OUTPUT}")
print("\nOriginal government workbook was not modified.")
print("Personal information was excluded from the report.")
