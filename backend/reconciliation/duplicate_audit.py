
import pandas as pd
import geopandas as gpd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

GIS = ROOT / "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
OUTPUT = ROOT / "outputs/reports/kaukuntla_duplicate_audit.xlsx"

def main():
    gdf = gpd.read_file(GIS)

    # Identify repeated parcel identifiers
    duplicates = gdf[
        gdf["parcel_num"].duplicated(keep=False)
    ].copy()

    # Check whether repeated identifiers have identical geometry
    duplicates["geometry_hash"] = (
        duplicates.geometry.to_wkb().map(lambda x: __import__("hashlib").sha256(x).hexdigest())
    )

    report = (
        duplicates.drop(columns="geometry")
        .merge(
            duplicates[["parcel_num", "geometry_hash"]],
            on="parcel_num",
            suffixes=("_a", "_b")
        )
    )

    # Simpler parcel-level summary
    summary = duplicates.groupby("parcel_num").agg(
        Feature_Count=("cropmentis_feature_id", "count"),
        Feature_IDs=("cropmentis_feature_id",
                     lambda x: ", ".join(x.astype(str))),
        Geometry_Count=("geometry_hash", "nunique")
    ).reset_index()

    summary["Duplicate_Type"] = summary["Geometry_Count"].map(
        lambda x: "IDENTICAL_GEOMETRY" if x == 1
        else "DIFFERENT_GEOMETRIES"
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(
            writer, sheet_name="Duplicate_Summary", index=False
        )
        duplicates.drop(columns="geometry").to_excel(
            writer, sheet_name="Duplicate_Features", index=False
        )

    print("\n===== DUPLICATE PARCEL AUDIT =====")
    print("Repeated feature rows:", len(duplicates))
    print("Unique repeated identifiers:", len(summary))
    print(summary.to_string(index=False))
    print("\nSaved:", OUTPUT)

if __name__ == "__main__":
    main()
