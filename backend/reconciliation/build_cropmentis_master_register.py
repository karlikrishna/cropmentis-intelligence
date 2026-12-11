
from pathlib import Path
import re
import pandas as pd
import geopandas as gpd

# --------------------------------------------------
# INPUT FILES
# --------------------------------------------------

CROSSWALK_FILE = Path(
    "outputs/reports/parent_subdivision_crosswalk/"
    "parent_subdivision_crosswalk.csv"
)

GIS_FILE = Path(
    "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
)

SATELLITE_FILE = Path(
    "outputs/reports/parcel_ndvi_quality_control/"
    "kaukuntla_ndvi_quality_control.csv"
)

OUTPUT_FOLDER = Path(
    "outputs/reports/cropmentis_master_register"
)
OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# REFERENCE NORMALIZATION
# --------------------------------------------------

def normalize_reference(value):
    if pd.isna(value):
        return None

    value = str(value).strip()

    if not value or value.lower() in {"nan", "none"}:
        return None

    if re.fullmatch(r"\d+\.0", value):
        value = value[:-2]

    return value


# --------------------------------------------------
# 1. LOAD WORKBOOK CROSSWALK
# --------------------------------------------------

print("Loading workbook crosswalk...")

detail = pd.read_csv(
    CROSSWALK_FILE,
    dtype=str
)

detail["parent_survey_key"] = (
    detail["parent_survey_key"].apply(normalize_reference)
)

detail["subdivision_key"] = (
    detail["subdivision_key"].apply(normalize_reference)
)

# Convert relevant numeric fields.
numeric_fields = [
    "SurveyExtent",
    "Survey_Acres",
    "Survey_Guntas",
    "CropSown_Acres",
    "CropSown_Guntas"
]

for column in numeric_fields:
    if column in detail.columns:
        detail[column] = pd.to_numeric(
            detail[column],
            errors="coerce"
        )

print("Workbook records:", len(detail))


# --------------------------------------------------
# 2. REBUILD GIS LOOKUP WITH CORRECT AREA CRS
# --------------------------------------------------

print("\nLoading and projecting cadastral GIS...")

gis = gpd.read_file(GIS_FILE)

if "parcel_num" not in gis.columns:
    raise ValueError("GIS parcel_num field is missing.")

gis["gis_feature_id"] = range(1, len(gis) + 1)

gis["parent_survey_key"] = (
    gis["parcel_num"].apply(normalize_reference)
)

# EPSG:32643 is the projected CRS used in this project.
gis_projected = gis.to_crs("EPSG:32643")

gis_projected["gis_area_hectares"] = (
    gis_projected.geometry.area / 10000
)

gis_lookup = (
    gis_projected.dropna(subset=["parent_survey_key"])
    .groupby("parent_survey_key")
    .agg(
        master_gis_feature_count=("gis_feature_id", "count"),
        master_gis_feature_ids=(
            "gis_feature_id",
            lambda x: ", ".join(map(str, x))
        ),
        master_gis_area_hectares=(
            "gis_area_hectares", "sum"
        )
    )
    .reset_index()
)

def classify_gis(count):
    if count == 0:
        return "No GIS match"
    if count == 1:
        return "One GIS feature candidate"
    return "Multiple GIS features - review"


# --------------------------------------------------
# 3. LOAD SATELLITE PARENT-LEVEL EVIDENCE
# --------------------------------------------------

print("\nLoading satellite quality-control results...")

satellite = pd.read_csv(
    SATELLITE_FILE,
    dtype=str
)

if "parcel_num" not in satellite.columns:
    raise ValueError(
        "Satellite report does not contain parcel_num."
    )

satellite["parent_survey_key"] = (
    satellite["parcel_num"].apply(normalize_reference)
)

satellite_numeric = [
    "dec_mean_ndvi",
    "feb_mean_ndvi",
    "mean_ndvi_change",
    "dec_valid_coverage_pct",
    "feb_valid_coverage_pct",
    "area_hectares"
]

for column in satellite_numeric:
    if column in satellite.columns:
        satellite[column] = pd.to_numeric(
            satellite[column],
            errors="coerce"
        )

# Keep only one satellite record per parent.
# If multiple geometries share a parent reference,
# do not average them automatically.
satellite_rows = []

for parent_key, group in satellite.groupby(
    "parent_survey_key",
    dropna=False
):
    if pd.isna(parent_key):
        continue

    if len(group) == 1:
        row = group.iloc[0]

        satellite_rows.append({
            "parent_survey_key": parent_key,
            "satellite_geometry_count": 1,
            "satellite_link_status": "One parent geometry",
            "satellite_dec_mean_ndvi": row.get("dec_mean_ndvi"),
            "satellite_feb_mean_ndvi": row.get("feb_mean_ndvi"),
            "satellite_mean_ndvi_change": row.get("mean_ndvi_change"),
            "satellite_dec_coverage_pct": row.get(
                "dec_valid_coverage_pct"
            ),
            "satellite_feb_coverage_pct": row.get(
                "feb_valid_coverage_pct"
            ),
            "satellite_quality_status": row.get(
                "quality_control_status"
            )
        })

    else:
        satellite_rows.append({
            "parent_survey_key": parent_key,
            "satellite_geometry_count": len(group),
            "satellite_link_status": (
                "Multiple satellite geometries - review"
            ),
            "satellite_dec_mean_ndvi": None,
            "satellite_feb_mean_ndvi": None,
            "satellite_mean_ndvi_change": None,
            "satellite_dec_coverage_pct": None,
            "satellite_feb_coverage_pct": None,
            "satellite_quality_status": "Review required"
        })

satellite_lookup = pd.DataFrame(satellite_rows)


# --------------------------------------------------
# 4. BUILD PARENT-LEVEL SUMMARY
# --------------------------------------------------

print("\nBuilding parent survey summary...")

parent_summary = (
    detail.groupby("parent_survey_key", dropna=False)
    .agg(
        workbook_record_count=("source_row_id", "count"),
        subdivision_count=("subdivision_key", "nunique"),
        crop_recorded_rows=(
            "crop_record_status",
            lambda x: (x == "Crop recorded").sum()
        ),
        crop_missing_rows=(
            "crop_record_status",
            lambda x: (x == "Crop identity missing").sum()
        ),
        recorded_crop_names=(
            "CropName",
            lambda x: ", ".join(sorted(set(
                str(v).strip()
                for v in x
                if pd.notna(v) and str(v).strip()
            )))
        ),
        recorded_crop_types=(
            "CropType",
            lambda x: ", ".join(sorted(set(
                str(v).strip()
                for v in x
                if pd.notna(v) and str(v).strip()
            )))
        ),
        recorded_survey_extent_sum=("SurveyExtent", "sum"),
        recorded_crop_sown_acres_sum=("CropSown_Acres", "sum"),
        recorded_crop_sown_guntas_sum=("CropSown_Guntas", "sum")
    )
    .reset_index()
)

parent_summary = parent_summary.merge(
    gis_lookup,
    on="parent_survey_key",
    how="left",
    validate="one_to_one"
)

parent_summary["master_gis_feature_count"] = (
    parent_summary["master_gis_feature_count"]
    .fillna(0)
    .astype(int)
)

parent_summary["gis_reconciliation_status"] = (
    parent_summary["master_gis_feature_count"]
    .apply(classify_gis)
)

parent_summary = parent_summary.merge(
    satellite_lookup,
    on="parent_survey_key",
    how="left",
    validate="one_to_one"
)

parent_summary["satellite_link_status"] = (
    parent_summary["satellite_link_status"]
    .fillna("No satellite assessment linked")
)


# --------------------------------------------------
# 5. BUILD MASTER SUBDIVISION REGISTER
# --------------------------------------------------

print("\nConnecting subdivision records to parent intelligence...")

master = detail.merge(
    parent_summary,
    on="parent_survey_key",
    how="left",
    suffixes=("", "_parent"),
    validate="many_to_one"
)

# Remove farmer-identifying fields.
personal_fields = [
    "PPBNO",
    "FarmerName",
    "FatherName",
    "MobileNo"
]

master = master.drop(
    columns=personal_fields,
    errors="ignore"
)

# --------------------------------------------------
# 6. BUILD EXCEPTION REGISTER
# --------------------------------------------------

exceptions = master[
    (master["gis_reconciliation_status"] != "One GIS feature candidate")
    | (master["crop_record_status"] == "Crop identity missing")
    | (master["satellite_link_status"].str.contains(
        "review", case=False, na=False
    ))
].copy()


# --------------------------------------------------
# 7. EXPORT MASTER REGISTER
# --------------------------------------------------

csv_file = OUTPUT_FOLDER / "cropmentis_master_subdivision_register.csv"
excel_file = OUTPUT_FOLDER / "cropmentis_master_intelligence_register.xlsx"

master.to_csv(csv_file, index=False)

with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:

    master.to_excel(
        writer,
        sheet_name="Subdivision Register",
        index=False
    )

    parent_summary.to_excel(
        writer,
        sheet_name="Parent Intelligence",
        index=False
    )

    exceptions.to_excel(
        writer,
        sheet_name="Exceptions",
        index=False
    )

    gis_lookup.to_excel(
        writer,
        sheet_name="GIS Lookup",
        index=False
    )

    satellite_lookup.to_excel(
        writer,
        sheet_name="Satellite Evidence",
        index=False
    )


# --------------------------------------------------
# 8. AUDIT SUMMARY
# --------------------------------------------------

print("\n======================================")
print("CROPMENTIS MASTER REGISTER COMPLETE")
print("======================================")

print("Workbook records:", len(master))
print("Unique parent references:", len(parent_summary))

print("\nGIS parent reconciliation:")
print(
    parent_summary["gis_reconciliation_status"]
    .value_counts()
    .to_string()
)

print("\nCrop record status:")
print(
    master["crop_record_status"]
    .value_counts()
    .to_string()
)

print("\nSatellite linkage status:")
print(
    parent_summary["satellite_link_status"]
    .value_counts()
    .to_string()
)

print("\nException rows:", len(exceptions))

print("\nCSV:", csv_file)
print("Excel:", excel_file)

print("\nMASTER REGISTER GENERATION COMPLETE")
