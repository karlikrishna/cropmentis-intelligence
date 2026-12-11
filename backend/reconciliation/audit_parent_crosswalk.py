
from pathlib import Path
import pandas as pd
import geopandas as gpd

crosswalk_file = Path(
    "outputs/reports/parent_subdivision_crosswalk/"
    "parent_subdivision_crosswalk.csv"
)

gis_file = Path(
    "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
)

output_folder = Path(
    "outputs/reports/parent_subdivision_crosswalk"
)

print("Loading crosswalk...")
df = pd.read_csv(crosswalk_file, dtype=str)

print("Loading original GIS...")
gis = gpd.read_file(gis_file)

# Reproject before calculating area.
gis_projected = gis.to_crs("EPSG:32643")

gis_projected["gis_area_hectares"] = (
    gis_projected.geometry.area / 10000
)

# Normalize GIS references for this audit.
gis_projected["parent_survey_key"] = (
    gis_projected["parcel_num"]
    .astype("string")
    .str.strip()
)

gis_projected.loc[
    gis_projected["parent_survey_key"].isin(["", "nan", "None"]),
    "parent_survey_key"
] = pd.NA

# Parent-level workbook summary.
parent = (
    df.groupby("parent_survey_key", dropna=False)
    .agg(
        workbook_rows=("source_row_id", "count"),
        subdivision_count=("subdivision_key", "nunique"),
        gis_match_status=("gis_match_status", "first"),
        gis_feature_count=("gis_feature_count", "first"),
        crop_recorded_rows=(
            "crop_record_status",
            lambda x: (x == "Crop recorded").sum()
        ),
        crop_missing_rows=(
            "crop_record_status",
            lambda x: (x == "Crop identity missing").sum()
        )
    )
    .reset_index()
)

print("\nUNIQUE PARENT REFERENCE COUNTS")
print(parent["gis_match_status"].value_counts(dropna=False))

print("\nPARENT REFERENCES BY GIS STATUS")

for status, group in parent.groupby("gis_match_status"):
    print(f"\n{status}: {len(group)}")
    print(
        group["parent_survey_key"]
        .head(30)
        .to_list()
    )

# GIS duplicate reference audit.
gis_counts = (
    gis_projected.dropna(subset=["parent_survey_key"])
    .groupby("parent_survey_key")
    .agg(
        feature_count=("parent_survey_key", "size"),
        total_area_hectares=("gis_area_hectares", "sum")
    )
    .reset_index()
)

duplicate_gis = gis_counts[
    gis_counts["feature_count"] > 1
]

print("\nGIS AUDIT")
print("Total GIS features:", len(gis_projected))
print("Unique nonblank GIS parent references:", len(gis_counts))
print("Duplicate GIS parent references:", len(duplicate_gis))
print("\nDuplicate GIS references:")
print(duplicate_gis.to_string(index=False))

print("\nGIS area total (hectares):",
      round(gis_projected["gis_area_hectares"].sum(), 3))

# Export parent-level audit.
parent_file = output_folder / "parent_level_matching_audit.xlsx"

with pd.ExcelWriter(parent_file, engine="openpyxl") as writer:
    parent.to_excel(
        writer,
        sheet_name="Parent Match Audit",
        index=False
    )

    gis_counts.to_excel(
        writer,
        sheet_name="GIS Parent Counts",
        index=False
    )

    duplicate_gis.to_excel(
        writer,
        sheet_name="Duplicate GIS References",
        index=False
    )

print("\nAudit saved:", parent_file)
print("\nPARENT CROSSWALK AUDIT COMPLETE")
