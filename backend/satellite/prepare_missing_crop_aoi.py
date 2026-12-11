
from pathlib import Path
import re
import pandas as pd
import geopandas as gpd

ROOT = Path(__file__).resolve().parents[2]

GIS_FILE = ROOT / "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
CROSSWALK_FILE = ROOT / "outputs/reports/kaukuntla_missing_crop_gis_crosswalk.xlsx"

OUTPUT_DIR = ROOT / "data/processed/satellite_assessment"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_GEOJSON = OUTPUT_DIR / "kaukuntla_parent_satellite_candidates.geojson"
OUTPUT_CSV = OUTPUT_DIR / "kaukuntla_parent_satellite_candidates.csv"

def clean(value):
    if pd.isna(value):
        return ""
    value = str(value).strip()
    if value.lower() in {"", "-", "nan", "none", "null"}:
        return ""
    return value

def parent_number(value):
    value = clean(value)
    match = re.match(r"^(\d+)", value)
    return match.group(1) if match else ""

# Load existing datasets.
gis = gpd.read_file(GIS_FILE)
crosswalk = pd.read_excel(
    CROSSWALK_FILE,
    sheet_name="Survey_Crosswalk"
)

# Select parent references with exactly one GIS feature.
eligible = crosswalk[
    crosswalk["GIS_Feature_Count"] == 1
].copy()

eligible["Parent_Key"] = eligible["BaseSurveyNo"].apply(clean)

# Create GIS matching keys.
gis["Parent_Key"] = gis["parcel_num"].apply(parent_number)
gis["GIS_Parcel_Key"] = gis["parcel_num"].apply(clean)

# Keep only the selected parent references.
selected = gis[
    gis["Parent_Key"].isin(eligible["Parent_Key"])
].copy()

# Attach workbook audit information.
selected = selected.merge(
    eligible[
        [
            "Parent_Key",
            "Missing_Crop_Workbook_Rows",
            "Workbook_Subdivision_Count",
            "Workbook_Subdivisions"
        ]
    ],
    on="Parent_Key",
    how="inner",
    validate="one_to_one"
)

# Label the level of analysis explicitly.
selected["Assessment_Level"] = "PARENT_SURVEY_ONLY"
selected["Prediction_Status"] = "PENDING_SATELLITE_ANALYSIS"
selected["Subdivision_Allocation"] = "NOT_ESTABLISHED"

# Validate output counts.
print("\nSatellite assessment boundary preparation")
print("-----------------------------------------")
print("Selected parent references:", len(eligible))
print("GIS geometries extracted:", len(selected))
print("Missing-crop workbook rows represented:",
      selected["Missing_Crop_Workbook_Rows"].sum())

if len(selected) != len(eligible):
    raise ValueError(
        "Selected geometry count does not match eligible parent count."
    )

# Save geometry and a non-spatial inventory.
selected.to_file(OUTPUT_GEOJSON, driver="GeoJSON")

selected.drop(columns="geometry").to_csv(
    OUTPUT_CSV, index=False
)

print("\nFiles created:")
print(OUTPUT_GEOJSON)
print(OUTPUT_CSV)
print("\nNo government records or GIS source geometries were modified.")
print("All predictions remain pending satellite analysis.")
