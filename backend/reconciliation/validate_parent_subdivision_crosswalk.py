
from pathlib import Path
import re
import pandas as pd
import geopandas as gpd

# --------------------------------------------------
# FILES
# --------------------------------------------------

WORKBOOK = Path(
    "data/government_records/KOUKUNTLA_SURVEYWS_data(5).xlsx"
)

GIS_FILE = Path(
    "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
)

OUTPUT = Path(
    "outputs/reports/reconciliation_area_validation"
)
OUTPUT.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def clean_reference(value):
    """Normalize whitespace without changing Telugu subdivision text."""
    if pd.isna(value):
        return None

    value = str(value).strip()

    if not value or value.lower() in {"nan", "none"}:
        return None

    # Normalize numeric IDs that were accidentally stored as floats.
    if re.fullmatch(r"\d+\.0", value):
        value = value[:-2]

    return value


def clean_text(value):
    if pd.isna(value):
        return None

    value = str(value).strip()

    if not value or value.lower() in {"nan", "none"}:
        return None

    return value


def crop_record_status(row):
    crop_fields = [
        row.get("CropType"),
        row.get("CropName"),
        row.get("CropVarietyName")
    ]

    if any(clean_text(value) for value in crop_fields):
        return "Crop recorded"

    nocrop = clean_text(row.get("NoCrop"))

    if nocrop and nocrop.lower() not in {"-", "no", "nan"}:
        return "Explicit NoCrop - review source value"

    return "Crop identity missing"


# --------------------------------------------------
# 1. LOAD WORKBOOK
# --------------------------------------------------

print("Loading government workbook...")

df = pd.read_excel(WORKBOOK, dtype={
    "BaseSurveyNo": str,
    "SurveyNo": str
})

df["source_row_id"] = range(1, len(df) + 1)

df["parent_survey_key"] = df["BaseSurveyNo"].apply(
    clean_reference
)

df["subdivision_key"] = df["SurveyNo"].apply(
    clean_reference
)

df["crop_record_status"] = df.apply(
    crop_record_status,
    axis=1
)

df["parent_reference_status"] = df.apply(
    lambda row: (
        "Parent reference available"
        if row["parent_survey_key"]
        else "Missing parent reference"
    ),
    axis=1
)

print("Workbook rows:", len(df))


# --------------------------------------------------
# 2. LOAD GIS
# --------------------------------------------------

print("\nLoading cadastral GIS...")

gis = gpd.read_file(GIS_FILE)

if "parcel_num" not in gis.columns:
    raise ValueError("GIS file has no parcel_num field.")

gis["gis_feature_id"] = range(1, len(gis) + 1)

gis["parent_survey_key"] = gis["parcel_num"].apply(
    clean_reference
)

# Project geographic coordinates into metric CRS before area calculation.
# Source GIS remains unchanged; only the in-memory GeoDataFrame is projected.
gis = gis.to_crs("EPSG:32643")

gis["gis_area_hectares"] = (
    gis.geometry.area / 10000
)

gis_lookup = (
    gis.dropna(subset=["parent_survey_key"])
    .groupby("parent_survey_key")
    .agg(
        gis_feature_count=("gis_feature_id", "count"),
        gis_feature_ids=(
            "gis_feature_id",
            lambda values: ", ".join(map(str, values))
        ),
        gis_area_hectares=(
            "gis_area_hectares", "sum"
        )
    )
    .reset_index()
)

print("GIS features:", len(gis))
print("Unique GIS parent references:", len(gis_lookup))


# --------------------------------------------------
# 3. BUILD GIS PARENT MATCH
# --------------------------------------------------

crosswalk = df.merge(
    gis_lookup,
    on="parent_survey_key",
    how="left",
    validate="many_to_one"
)

crosswalk["gis_feature_count"] = (
    crosswalk["gis_feature_count"].fillna(0).astype(int)
)

def gis_match_status(count):
    if count == 0:
        return "No GIS parent match"
    if count == 1:
        return "One GIS parent candidate"
    return "Multiple GIS features - review"


crosswalk["gis_match_status"] = (
    crosswalk["gis_feature_count"].apply(gis_match_status)
)

# Satellite assessment is available only at parent geometry level.
crosswalk["satellite_link_level"] = (
    crosswalk["gis_match_status"].map({
        "One GIS parent candidate": "Parent geometry candidate",
        "Multiple GIS features - review": "Parent geometry requires review",
        "No GIS parent match": "No linked GIS geometry"
    })
)


# --------------------------------------------------
# 4. BUILD PARENT-LEVEL SUMMARY
# --------------------------------------------------

parent_summary = (
    crosswalk.groupby(
        "parent_survey_key",
        dropna=False
    )
    .agg(
        workbook_record_count=("source_row_id", "count"),
        unique_subdivision_count=("subdivision_key", "nunique"),
        recorded_crop_rows=(
            "crop_record_status",
            lambda values: (values == "Crop recorded").sum()
        ),
        missing_crop_rows=(
            "crop_record_status",
            lambda values: (values == "Crop identity missing").sum()
        ),
        survey_extent_total=("SurveyExtent", "sum"),
        crop_sown_acres_total=("CropSown_Acres", "sum"),
        crop_sown_guntas_total=("CropSown_Guntas", "sum"),
        crop_names=(
            "CropName",
            lambda values: ", ".join(
                sorted(set(
                    str(v).strip()
                    for v in values
                    if pd.notna(v) and str(v).strip()
                ))
            )
        ),
        gis_match_status=("gis_match_status", "first"),
        gis_feature_count=("gis_feature_count", "first"),
        gis_feature_ids=("gis_feature_ids", "first"),
        satellite_link_level=("satellite_link_level", "first")
    )
    .reset_index()
)

# Preserve parent records without a reference in the detail register.
parent_summary["parent_survey_key"] = (
    parent_summary["parent_survey_key"].fillna(
        "MISSING_PARENT_REFERENCE"
    )
)


# --------------------------------------------------
# 5. BUILD EXCEPTION REGISTER
# --------------------------------------------------

exceptions = crosswalk[
    (crosswalk["parent_reference_status"] != "Parent reference available")
    | (crosswalk["gis_match_status"] != "One GIS parent candidate")
    | (crosswalk["crop_record_status"] == "Crop identity missing")
].copy()

# --------------------------------------------------
# 6. REMOVE PERSONAL INFORMATION
# --------------------------------------------------

personal_columns = [
    "PPBNO",
    "FarmerName",
    "FatherName",
    "MobileNo"
]

crosswalk = crosswalk.drop(
    columns=personal_columns,
    errors="ignore"
)

exceptions = exceptions.drop(
    columns=personal_columns,
    errors="ignore"
)

# --------------------------------------------------
# 7. EXPORT
# --------------------------------------------------

detail_file = OUTPUT / "parent_subdivision_crosswalk.csv"
excel_file = OUTPUT / "parent_subdivision_crosswalk.xlsx"

crosswalk.to_csv(detail_file, index=False)

with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
    crosswalk.to_excel(
        writer,
        sheet_name="Subdivision Register",
        index=False
    )

    parent_summary.to_excel(
        writer,
        sheet_name="Parent Summary",
        index=False
    )

    exceptions.to_excel(
        writer,
        sheet_name="Exceptions",
        index=False
    )

    gis_lookup.to_excel(
        writer,
        sheet_name="GIS Parent Lookup",
        index=False
    )

# --------------------------------------------------
# 8. PRINT AUDIT SUMMARY
# --------------------------------------------------

print("\n======================================")
print("PARENT-SUBDIVISION CROSSWALK COMPLETE")
print("======================================")

print("Workbook records:", len(crosswalk))
print(
    "Unique parent references:",
    crosswalk["parent_survey_key"].nunique()
)

print("\nGIS matching status:")
print(crosswalk["gis_match_status"].value_counts())

print("\nCrop record status:")
print(crosswalk["crop_record_status"].value_counts())

print("\nParent reference status:")
print(crosswalk["parent_reference_status"].value_counts())

print("\nParent summary rows:", len(parent_summary))
print("Exception rows:", len(exceptions))

print("\nCSV:", detail_file)
print("Excel:", excel_file)

print("\nCROSSWALK GENERATION FINISHED")
