
from pathlib import Path
import pandas as pd

INPUT_FILE = Path(
    "outputs/reports/crop_satellite_evidence/"
    "cropmentis_crop_satellite_subdivision_register.csv"
)

OUTPUT = Path("outputs/reports/field_verification")
OUTPUT.mkdir(parents=True, exist_ok=True)

print("Loading Cropmentis records...")
df = pd.read_csv(INPUT_FILE, dtype=str)

# --------------------------------------------------
# 1. INDEPENDENT ISSUE FLAGS
# --------------------------------------------------

df["crop_data_missing"] = (
    df["crop_record_status"] == "Crop identity missing"
)

df["crop_data_recorded"] = (
    df["crop_record_status"] == "Crop recorded"
)

df["gis_unmatched"] = (
    df["gis_reconciliation_status"] == "No GIS match"
)

df["gis_duplicate_review"] = (
    df["gis_reconciliation_status"]
    == "Multiple GIS features - review"
)

df["gis_single_candidate"] = (
    df["gis_reconciliation_status"]
    == "One GIS feature candidate"
)

df["satellite_available"] = (
    df["satellite_link_status"] == "One parent geometry"
)

df["satellite_pending"] = (
    df["satellite_link_status"]
    == "No satellite assessment linked"
)

df["subdivision_boundary_pending"] = True

# --------------------------------------------------
# 2. ACTION FLAGS
# --------------------------------------------------

def actions(row):
    result = []

    if row["crop_data_missing"]:
        result.append("Review missing crop record")

    if row["gis_unmatched"]:
        result.append("Reconcile parent with GIS")

    if row["gis_duplicate_review"]:
        result.append("Review duplicate GIS features")

    if row["satellite_pending"]:
        result.append("Satellite assessment pending")

    if row["satellite_available"] and row["crop_data_recorded"]:
        result.append("Review crop record with parent satellite evidence")

    result.append("Subdivision boundary verification pending")

    return " | ".join(result)


df["recommended_actions"] = df.apply(actions, axis=1)

# Keep every issue independently visible.
issue_columns = [
    "crop_data_missing",
    "gis_unmatched",
    "gis_duplicate_review",
    "satellite_pending"
]

df["has_open_exception"] = df[issue_columns].any(axis=1)

# --------------------------------------------------
# 3. VILLAGE OFFICER WORKLIST
# --------------------------------------------------

village_queue = df[
    df["crop_data_missing"]
    | df["gis_unmatched"]
    | df["gis_duplicate_review"]
].copy()

# --------------------------------------------------
# 4. PARENT-LEVEL WORKLIST
# --------------------------------------------------

def unique_values(series):
    values = {
        str(v).strip()
        for v in series
        if pd.notna(v) and str(v).strip()
        and str(v).lower() != "nan"
    }
    return ", ".join(sorted(values))


parent = (
    df.groupby("parent_survey_key", dropna=False)
    .agg(
        workbook_record_count=("source_row_id", "count"),
        subdivision_count=("subdivision_key", "nunique"),
        subdivision_numbers=("SurveyNo", unique_values),

        crop_missing_rows=("crop_data_missing", "sum"),
        crop_recorded_rows=("crop_data_recorded", "sum"),

        gis_unmatched_rows=("gis_unmatched", "sum"),
        gis_duplicate_rows=("gis_duplicate_review", "sum"),

        satellite_pending_rows=("satellite_pending", "sum"),
        satellite_available_rows=("satellite_available", "sum"),

        gis_status=("gis_reconciliation_status", "first"),
        satellite_status=("satellite_link_status", "first"),

        december_ndvi=("satellite_dec_mean_ndvi", "first"),
        february_ndvi=("satellite_feb_mean_ndvi", "first"),
        ndvi_change=("satellite_mean_ndvi_change", "first")
    )
    .reset_index()
)

# Independent parent-level flags.
parent["parent_crop_review"] = parent["crop_missing_rows"] > 0
parent["parent_gis_unmatched"] = parent["gis_unmatched_rows"] > 0
parent["parent_gis_duplicate_review"] = (
    parent["gis_duplicate_rows"] > 0
)
parent["parent_satellite_pending"] = (
    parent["satellite_pending_rows"] > 0
)

parent["parent_has_open_exception"] = parent[
    [
        "parent_crop_review",
        "parent_gis_unmatched",
        "parent_gis_duplicate_review",
        "parent_satellite_pending"
    ]
].any(axis=1)

# Parent worklist: only parents with actionable exceptions.
mandal_queue = parent[
    parent["parent_has_open_exception"]
].copy()

# --------------------------------------------------
# 5. ISSUE SUMMARY
# --------------------------------------------------

summary = pd.DataFrame([
    {
        "Issue": "Missing crop identity",
        "Affected workbook rows": int(df["crop_data_missing"].sum())
    },
    {
        "Issue": "Unmatched GIS parent",
        "Affected workbook rows": int(df["gis_unmatched"].sum())
    },
    {
        "Issue": "Duplicate GIS parent review",
        "Affected workbook rows": int(df["gis_duplicate_review"].sum())
    },
    {
        "Issue": "Satellite assessment pending",
        "Affected workbook rows": int(df["satellite_pending"].sum())
    },
    {
        "Issue": "Parent-level satellite evidence available",
        "Affected workbook rows": int(df["satellite_available"].sum())
    },
    {
        "Issue": "Subdivision boundary not verified",
        "Affected workbook rows": len(df)
    }
])

parent_summary = pd.DataFrame([
    {
        "Issue": "Parents with missing crop records",
        "Affected parents": int(parent["parent_crop_review"].sum())
    },
    {
        "Issue": "Parents with unmatched GIS",
        "Affected parents": int(parent["parent_gis_unmatched"].sum())
    },
    {
        "Issue": "Parents with duplicate GIS review",
        "Affected parents": int(
            parent["parent_gis_duplicate_review"].sum()
        )
    },
    {
        "Issue": "Parents with satellite assessment pending",
        "Affected parents": int(
            parent["parent_satellite_pending"].sum()
        )
    }
])

# --------------------------------------------------
# 6. EXPORT
# --------------------------------------------------

csv_file = OUTPUT / "cropmentis_independent_issue_flags.csv"
excel_file = OUTPUT / "cropmentis_improved_verification_queue.xlsx"

df.to_csv(csv_file, index=False)

with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:

    df.to_excel(
        writer,
        sheet_name="All Subdivision Records",
        index=False
    )

    village_queue.to_excel(
        writer,
        sheet_name="Village Officer Queue",
        index=False
    )

    parent.to_excel(
        writer,
        sheet_name="All Parent Surveys",
        index=False
    )

    mandal_queue.to_excel(
        writer,
        sheet_name="Mandal District Queue",
        index=False
    )

    summary.to_excel(
        writer,
        sheet_name="Row Issue Summary",
        index=False
    )

    parent_summary.to_excel(
        writer,
        sheet_name="Parent Issue Summary",
        index=False
    )

# --------------------------------------------------
# 7. AUDIT
# --------------------------------------------------

print("\n======================================")
print("IMPROVED VERIFICATION QUEUE COMPLETE")
print("======================================")

print("Workbook records:", len(df))
print("Unique parent references:", len(parent))

print("\nIndependent workbook-row issue counts:")
print(summary.to_string(index=False))

print("\nIndependent parent issue counts:")
print(parent_summary.to_string(index=False))

print("\nVillage officer queue:", len(village_queue))
print("Mandal/district parent queue:", len(mandal_queue))

print("\nCSV:", csv_file)
print("Excel:", excel_file)

print("\nVERIFICATION QUEUE AUDIT COMPLETE")
