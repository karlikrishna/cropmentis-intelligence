
from pathlib import Path
import pandas as pd
import geopandas as gpd

# ==================================================
# CROPMENTIS — PARCEL IDENTITY INVESTIGATION
# ==================================================

ROOT = Path(__file__).resolve().parents[2]

GIS_FILE = (
    ROOT / "data" / "gis_boundaries"
    / "Cropmentis_Kaukuntla_Existing_GIS.geojson"
)

WORKBOOK_FILE = (
    ROOT / "data" / "government_records"
    / "KOUKUNTLA_SURVEYWS_data(5).xlsx"
)

OUTPUT_DIR = ROOT / "outputs" / "reports"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "parcel_identity_register.xlsx"


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def clean_id(value):
    if pd.isna(value):
        return ""

    value = str(value).strip()

    if value.endswith(".0"):
        value = value[:-2]

    return value


def parent_id(value):
    value = clean_id(value)

    if not value:
        return ""

    return value.split("/")[0].strip()


# ==================================================
# LOAD SOURCE DATA
# ==================================================

print("\nLoading GIS and government records...")

gdf = gpd.read_file(GIS_FILE)
gov = pd.read_excel(WORKBOOK_FILE)

required_columns = [
    "parcel_num",
    "cropmentis_feature_id"
]

missing_columns = [
    col for col in required_columns
    if col not in gdf.columns
]

if missing_columns:
    raise ValueError(
        f"Missing GIS columns: {missing_columns}"
    )

if "BaseSurveyNo" not in gov.columns:
    raise ValueError(
        "BaseSurveyNo column not found in workbook"
    )

# Preserve source attributes.
gdf["parcel_id_clean"] = (
    gdf["parcel_num"].apply(clean_id)
)

gov_parent_ids = set(
    gov["BaseSurveyNo"]
    .dropna()
    .apply(clean_id)
)

# Convert GIS geometry to UTM Zone 43N for metric calculations.
metric = gdf.to_crs(epsg=32643).copy()

metric["area_acres"] = (
    metric.geometry.area / 4046.8564224
)


# ==================================================
# IDENTIFY DUPLICATE AND MISSING IDENTIFIERS
# ==================================================

duplicate_mask = (
    metric["parcel_id_clean"].ne("")
    & metric["parcel_id_clean"].duplicated(keep=False)
)

missing_mask = metric["parcel_id_clean"].eq("")

flagged = metric[
    duplicate_mask | missing_mask
].copy()

identified = metric[
    metric["parcel_id_clean"].ne("")
].copy()

if identified.empty:
    raise ValueError(
        "No identified GIS parcels available for comparison."
    )

print(f"Total GIS features: {len(metric)}")
print(f"Flagged features: {len(flagged)}")


# ==================================================
# BUILD INVESTIGATION REGISTER
# ==================================================

records = []

for idx, row in flagged.iterrows():

    feature_id = row.get(
        "cropmentis_feature_id", ""
    )

    existing_id = row["parcel_id_clean"]

    centroid = row.geometry.centroid

    # Exclude the feature being investigated.
    candidates = identified[
        identified.index != idx
    ].copy()

    # For duplicate identifiers, exclude all features
    # carrying the same identifier from nearest comparison.
    if existing_id:

        different_id_candidates = candidates[
            candidates["parcel_id_clean"] != existing_id
        ]

        if not different_id_candidates.empty:
            candidates = different_id_candidates

    if candidates.empty:
        raise ValueError(
            f"No eligible comparison parcel for {feature_id}"
        )

    # Calculate centroid distance in metres.
    candidate_centroids = candidates.geometry.centroid

    distances = candidate_centroids.distance(
        centroid
    )

    nearest_idx = distances.idxmin()

    nearest_distance = float(
        distances.loc[nearest_idx]
    )

    nearest_row = candidates.loc[nearest_idx]

    nearest_id = nearest_row["parcel_id_clean"]

    candidate_parent = parent_id(nearest_id)

    # Classify the identifier issue.
    if existing_id:
        identifier_status = "DUPLICATE"
        recommended_action = (
            "Verify repeated identifier against "
            "official cadastral source"
        )
    else:
        identifier_status = "MISSING"
        recommended_action = (
            "Investigate missing cadastral identifier"
        )

    # This is only a reference-presence check.
    # It does not establish parcel identity.
    if candidate_parent in gov_parent_ids:
        workbook_status = "PARENT_REFERENCE_EXISTS"
    else:
        workbook_status = "NO_EXACT_PARENT_REFERENCE"

    records.append({

        "Feature_ID": feature_id,

        "Existing_Parcel_ID": existing_id,

        "Identifier_Status": identifier_status,

        "Area_Acres": round(
            row["area_acres"], 4
        ),

        "Centroid_X_UTM43N": round(
            centroid.x, 3
        ),

        "Centroid_Y_UTM43N": round(
            centroid.y, 3
        ),

        "Nearest_Identified_Parcel": nearest_id,

        "Nearest_Feature_ID": nearest_row.get(
            "cropmentis_feature_id", ""
        ),

        "Nearest_Distance_M": round(
            nearest_distance, 2
        ),

        "Candidate_Parent_Survey": candidate_parent,

        "Workbook_Reference_Status": workbook_status,

        "Investigation_Status": (
            "PENDING_MANUAL_VERIFICATION"
        ),

        "Recommended_Action": recommended_action

    })


# ==================================================
# CREATE DATAFRAME
# ==================================================

register = pd.DataFrame(records)

if register.empty:
    raise ValueError(
        "No flagged features found. Check the source data."
    )

register = register.sort_values(
    by=["Identifier_Status", "Area_Acres"],
    ascending=[True, False]
)


# ==================================================
# SUMMARY
# ==================================================

missing_records = register[
    register["Identifier_Status"] == "MISSING"
]

duplicate_records = register[
    register["Identifier_Status"] == "DUPLICATE"
]

summary = pd.DataFrame([

    ["Total GIS features", len(metric)],

    ["Flagged features", len(register)],

    ["Missing identifier features", len(missing_records)],

    ["Duplicate identifier features", len(duplicate_records)],

    [
        "Missing-ID area (acres)",
        round(missing_records["Area_Acres"].sum(), 4)
    ],

    [
        "Duplicate-ID area (acres)",
        round(duplicate_records["Area_Acres"].sum(), 4)
    ],

    [
        "Total flagged area (acres)",
        round(register["Area_Acres"].sum(), 4)
    ],

    [
        "Features requiring manual verification",
        len(register)
    ]

], columns=["Metric", "Value"])


# ==================================================
# EXPORT EXCEL REPORT
# ==================================================

with pd.ExcelWriter(
    OUTPUT_FILE,
    engine="openpyxl"
) as writer:

    summary.to_excel(
        writer,
        sheet_name="Summary",
        index=False
    )

    register.to_excel(
        writer,
        sheet_name="Investigation_Register",
        index=False
    )

    missing_records.to_excel(
        writer,
        sheet_name="Missing_ID_Features",
        index=False
    )

    duplicate_records.to_excel(
        writer,
        sheet_name="Duplicate_ID_Features",
        index=False
    )


# ==================================================
# TERMINAL OUTPUT
# ==================================================

print("\n===== PARCEL IDENTITY REGISTER =====")

print(summary.to_string(index=False))

print("\n===== INVESTIGATION REGISTER PREVIEW =====")

print(
    register[
        [
            "Feature_ID",
            "Existing_Parcel_ID",
            "Identifier_Status",
            "Area_Acres",
            "Nearest_Identified_Parcel",
            "Nearest_Feature_ID",
            "Nearest_Distance_M",
            "Candidate_Parent_Survey",
            "Workbook_Reference_Status"
        ]
    ].head(15).to_string(index=False)
)

print("\n===== VALIDATION =====")

self_matches = register[
    register["Feature_ID"]
    == register["Nearest_Feature_ID"]
]

print(
    "Self-matches:",
    len(self_matches)
)

print(
    "Manual verification required:",
    len(register)
)

print(f"\nExcel report created: {OUTPUT_FILE}")

print(
    "\nOriginal GIS and government workbook "
    "were not modified."
)
