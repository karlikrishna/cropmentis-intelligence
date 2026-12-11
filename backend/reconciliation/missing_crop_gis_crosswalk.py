
from pathlib import Path
import pandas as pd
import geopandas as gpd
import re

ROOT = Path(__file__).resolve().parents[2]

WORKBOOK = ROOT / "data/government_records/KOUKUNTLA_SURVEYWS_data(5).xlsx"
GIS_FILE = ROOT / "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
OUTPUT = ROOT / "outputs/reports/kaukuntla_missing_crop_gis_crosswalk.xlsx"

def clean(value):
    if pd.isna(value):
        return ""
    value = str(value).strip()
    if value.lower() in {"", "nan", "none", "null", "-"}:
        return ""
    return value

def parent_number(value):
    value = clean(value)
    match = re.match(r"^(\d+)", value)
    return match.group(1) if match else ""

# Read source datasets.
wb = pd.read_excel(WORKBOOK, sheet_name="Sheet1")
gis = gpd.read_file(GIS_FILE)

# Identify rows with all crop identity fields missing.
crop_fields = ["CropType", "CropName", "CropVarietyName"]

missing_crop = wb[
    wb[crop_fields].apply(
        lambda row: all(not clean(v) for v in row), axis=1
    )
].copy()

# Prepare clean matching keys.
missing_crop["BaseSurvey_Key"] = (
    missing_crop["BaseSurveyNo"].apply(clean)
)

missing_crop["Survey_Key"] = (
    missing_crop["SurveyNo"].apply(clean)
)

gis["GIS_Parcel_Key"] = gis["parcel_num"].apply(clean)
gis["GIS_Parent_Key"] = gis["GIS_Parcel_Key"].apply(parent_number)

# Ignore GIS records without a usable parcel reference.
valid_gis = gis[gis["GIS_Parent_Key"] != ""].copy()

# Group GIS features by numeric parent reference.
gis_groups = {
    key: group
    for key, group in valid_gis.groupby("GIS_Parent_Key")
}

results = []

for base, group in missing_crop.groupby("BaseSurvey_Key", dropna=False):
    if not base:
        continue

    matches = gis_groups.get(base)

    if matches is None or matches.empty:
        status = "NO_GIS_PARENT_CANDIDATE"
        matched_features = 0
        parcel_values = ""
        feature_ids = ""
        feature_refs = ""
    else:
        parcel_values = ", ".join(
            sorted(matches["GIS_Parcel_Key"].unique())
        )
        feature_ids = ", ".join(
            sorted(matches["id"].astype(str).unique())
        )
        feature_refs = ", ".join(
            sorted(matches["cropmentis_feature_id"].astype(str).unique())
        )
        matched_features = len(matches)

        exact_parent = any(
            p == base for p in matches["GIS_Parcel_Key"]
        )

        status = (
            "PARENT_REFERENCE_CANDIDATE_NOT_VERIFIED"
            if not exact_parent
            else "PARENT_REFERENCE_MATCH_REQUIRES_SUBDIVISION_CHECK"
        )

    results.append({
        "BaseSurveyNo": base,
        "Missing_Crop_Workbook_Rows": len(group),
        "Workbook_Subdivision_Count": group["Survey_Key"].nunique(),
        "Workbook_Subdivisions": ", ".join(
            sorted(group["Survey_Key"].dropna().unique())
        ),
        "GIS_Feature_Count": matched_features,
        "GIS_Parcel_Numbers": parcel_values,
        "GIS_Feature_IDs": feature_ids,
        "Cropmentis_Feature_Refs": feature_refs,
        "Match_Status": status
    })

crosswalk = pd.DataFrame(results)

# GIS feature-level inventory.
gis_inventory = gis.drop(columns="geometry").copy()
gis_inventory["GIS_Parcel_Key"] = gis_inventory["parcel_num"].apply(clean)
gis_inventory["GIS_Parent_Key"] = gis_inventory["GIS_Parcel_Key"].apply(parent_number)
gis_inventory["Cropmentis_Data_Missing"] = gis_inventory["cropmentis_data"].isna()

# Summary.
summary = pd.DataFrame([
    ["Missing crop workbook rows", len(missing_crop)],
    ["Unique workbook parent survey references", missing_crop["BaseSurvey_Key"].nunique()],
    ["GIS features", len(gis)],
    ["GIS features with blank parcel references",
     int((gis["parcel_num"].apply(clean) == "").sum())],
    ["GIS features with missing cropmentis_data",
     int(gis["cropmentis_data"].isna().sum())],
    ["Parent references with GIS candidates",
     int(crosswalk["GIS_Feature_Count"].gt(0).sum())],
    ["Parent references without GIS candidates",
     int(crosswalk["GIS_Feature_Count"].eq(0).sum())],
], columns=["Metric", "Count"])

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
    summary.to_excel(writer, sheet_name="Summary", index=False)
    crosswalk.to_excel(writer, sheet_name="Survey_Crosswalk", index=False)
    crosswalk[
        crosswalk["GIS_Feature_Count"] == 0
    ].to_excel(writer, sheet_name="No_GIS_Candidate", index=False)
    gis_inventory.to_excel(writer, sheet_name="GIS_Inventory", index=False)

print("\nKaukuntla missing-crop GIS crosswalk completed.")
print(summary.to_string(index=False))
print(f"\nSaved: {OUTPUT}")
print("\nParent matches are candidates, not verified subdivision matches.")
