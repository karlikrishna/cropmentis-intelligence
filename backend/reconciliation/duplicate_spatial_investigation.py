
import geopandas as gpd
import pandas as pd
from pathlib import Path
from itertools import combinations

ROOT = Path(__file__).resolve().parents[2]

GIS = ROOT / "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
OUTPUT = ROOT / "outputs/reports/duplicate_spatial_investigation.xlsx"
GEOJSON = ROOT / "outputs/reports/duplicate_features.geojson"

def main():
    gdf = gpd.read_file(GIS)

    metric = gdf.to_crs("EPSG:32643").copy()

    metric["area_sqm"] = metric.geometry.area
    metric["area_acres"] = metric["area_sqm"] / 4046.8564224

    metric["centroid_x"] = metric.geometry.centroid.x
    metric["centroid_y"] = metric.geometry.centroid.y

    # Blank identifiers must remain separate features
    duplicate_mask = (
        metric["parcel_num"].isna()
        | metric["parcel_num"].astype(str).str.strip().eq("")
        | metric["parcel_num"].duplicated(keep=False)
    )

    duplicates = metric[duplicate_mask].copy()

    # Inspect relevant source attributes
    columns = [
        "cropmentis_feature_id",
        "parcel_num",
        "geometry_source",
        "cropmentis_data",
        "satellite_pattern_id",
        "relative_assignment_score",
        "area_sqm",
        "area_acres",
        "centroid_x",
        "centroid_y"
    ]

    columns = [c for c in columns if c in duplicates.columns]

    pair_results = []

    for parcel_id, group in duplicates.groupby(
        "parcel_num", dropna=False
    ):
        if pd.isna(parcel_id) or str(parcel_id).strip() == "":
            continue

        for (_, a), (_, b) in combinations(group.iterrows(), 2):
            distance = a.geometry.centroid.distance(
                b.geometry.centroid
            )

            intersection = a.geometry.intersection(b.geometry)
            overlap = intersection.area

            pair_results.append({
                "Parcel_ID": parcel_id,
                "Feature_A": a["cropmentis_feature_id"],
                "Feature_B": b["cropmentis_feature_id"],
                "Centroid_Distance_M": round(distance, 2),
                "Overlap_Sqm": round(overlap, 2),
                "Area_A_Acres": round(a["area_acres"], 4),
                "Area_B_Acres": round(b["area_acres"], 4),
                "Spatial_Relationship": (
                    "OVERLAPPING"
                    if overlap > 1
                    else "NON_OVERLAPPING"
                )
            })

    pairs = pd.DataFrame(pair_results)

    summary = (
        duplicates.assign(
            identifier_status=duplicates["parcel_num"].apply(
                lambda x: "MISSING" if pd.isna(x) or str(x).strip() == ""
                else "DUPLICATE"
            )
        )
        .groupby("identifier_status")
        .agg(
            Feature_Count=("cropmentis_feature_id", "count"),
            Total_Area_Acres=("area_acres", "sum")
        )
        .reset_index()
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        duplicates[columns].to_excel(
            writer, sheet_name="Duplicate_Features", index=False
        )
        pairs.to_excel(
            writer, sheet_name="Pairwise_Spatial_Check", index=False
        )
        summary.to_excel(
            writer, sheet_name="Summary", index=False
        )

    # Export original geographic coordinates for map inspection
    duplicates.to_crs("EPSG:4326").to_file(
        GEOJSON, driver="GeoJSON"
    )

    print("\n===== DUPLICATE SPATIAL INVESTIGATION =====")
    print(summary.to_string(index=False))
    print("\nPAIRWISE COMPARISON")
    print(pairs.to_string(index=False))
    print("\nExcel report:", OUTPUT)
    print("GIS features:", GEOJSON)

if __name__ == "__main__":
    main()
