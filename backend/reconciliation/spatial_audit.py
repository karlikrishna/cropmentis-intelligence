
import pandas as pd
import geopandas as gpd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

EXCEL = ROOT / "data/government_records/KOUKUNTLA_SURVEYWS_data(5).xlsx"
GIS = ROOT / "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
OUTPUT = ROOT / "outputs/reports/kaukuntla_spatial_audit.xlsx"

# Kaukuntla coordinates fall in UTM Zone 43N
METRIC_CRS = "EPSG:32643"


def main():
    print("\nCROPMЕNTIS SPATIAL AUDIT STARTED")

    df = pd.read_excel(EXCEL, dtype=str)
    gdf = gpd.read_file(GIS)

    # Validate source geometry
    if gdf.crs is None:
        raise ValueError("GIS CRS is missing")

    if gdf.geometry.isna().any():
        raise ValueError("GIS contains missing geometries")

    # Preserve source geometry and calculate areas in metres
    metric = gdf.to_crs(METRIC_CRS).copy()

    metric["area_sqm"] = metric.geometry.area
    metric["area_hectares"] = metric["area_sqm"] / 10000
    metric["area_acres"] = metric["area_sqm"] / 4046.8564224

    metric["geometry_valid"] = metric.geometry.is_valid
    metric["geometry_empty"] = metric.geometry.is_empty

    # Identify duplicate parcel identifiers
    metric["parcel_id_duplicate"] = (
        metric["parcel_num"].duplicated(keep=False)
    )

    # Polygon area summary
    print("\n===== GIS AREA SUMMARY =====")
    print("Total polygons:", len(metric))
    print("Total GIS area (ha):", round(metric["area_hectares"].sum(), 3))
    print("Total GIS area (acres):", round(metric["area_acres"].sum(), 3))
    print("Invalid geometries:", (~metric["geometry_valid"]).sum())
    print("Duplicate parcel identifiers:",
          metric["parcel_id_duplicate"].sum())

    # Check polygon overlaps
    overlap_rows = []

    spatial_index = metric.sindex

    for i, geom in enumerate(metric.geometry):
        if geom is None or geom.is_empty or not geom.is_valid:
            continue

        candidates = spatial_index.query(geom, predicate="intersects")

        for j in candidates:
            j = int(j)

            if j <= i:
                continue

            other = metric.geometry.iloc[j]

            if other is None or other.is_empty or not other.is_valid:
                continue

            intersection = geom.intersection(other)
            overlap_area = intersection.area

            # Ignore boundary-only contact and numerical noise
            if overlap_area > 1:
                overlap_rows.append({
                    "Parcel_A": metric.iloc[i]["parcel_num"],
                    "Feature_A": metric.iloc[i]["cropmentis_feature_id"],
                    "Parcel_B": metric.iloc[j]["parcel_num"],
                    "Feature_B": metric.iloc[j]["cropmentis_feature_id"],
                    "Overlap_sqm": round(overlap_area, 2),
                    "Overlap_hectares": round(overlap_area / 10000, 6)
                })

    overlaps = pd.DataFrame(overlap_rows)

    # Government record inventory
    df["BaseSurveyNo"] = df["BaseSurveyNo"].astype("string").str.strip()
    df["SurveyNo"] = df["SurveyNo"].astype("string").str.strip()

    government_summary = (
        df.groupby("BaseSurveyNo", dropna=False)
        .agg(
            Record_Count=("SurveyNo", "size"),
            Unique_Subdivisions=("SurveyNo", "nunique"),
            Crop_Names=("CropName",
                        lambda x: ", ".join(sorted(x.dropna().unique())))
        )
        .reset_index()
    )

    gis_summary = (
        metric.groupby("parcel_num", dropna=False)
        .agg(
            GIS_Polygon_Count=("parcel_num", "size"),
            GIS_Area_Hectares=("area_hectares", "sum"),
            GIS_Area_Acres=("area_acres", "sum")
        )
        .reset_index()
    )

    # Parent-level identifier comparison only.
    # This is NOT subdivision-level spatial confirmation.
    gis_parent = metric.copy()
    gis_parent["BaseSurveyNo"] = (
        gis_parent["parcel_num"]
        .astype("string")
        .str.extract(r"^(\d+)", expand=False)
    )

    parent_gis_summary = (
        gis_parent.groupby("BaseSurveyNo", dropna=False)
        .agg(
            GIS_Polygon_Count=("parcel_num", "size"),
            GIS_Area_Hectares=("area_hectares", "sum"),
            GIS_Area_Acres=("area_acres", "sum")
        )
        .reset_index()
    )

    parent_comparison = government_summary.merge(
        parent_gis_summary,
        on="BaseSurveyNo",
        how="outer",
        indicator=True
    )

    parent_comparison["Reconciliation_Status"] = (
        parent_comparison["_merge"].map({
            "both": "PARENT_IDENTIFIER_PRESENT_BOTH",
            "left_only": "GOVERNMENT_ONLY",
            "right_only": "GIS_ONLY"
        })
    )

    # Export report
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        metric.drop(columns="geometry").to_excel(
            writer, sheet_name="GIS_Area_Inventory", index=False
        )

        government_summary.to_excel(
            writer, sheet_name="Government_Inventory", index=False
        )

        gis_summary.to_excel(
            writer, sheet_name="GIS_Parcel_Inventory", index=False
        )

        parent_comparison.to_excel(
            writer, sheet_name="Parent_Area_Comparison", index=False
        )

        overlaps.to_excel(
            writer, sheet_name="Polygon_Overlaps", index=False
        )

    print("\n===== SPATIAL AUDIT COMPLETE =====")
    print("Polygon overlaps:", len(overlaps))
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()
