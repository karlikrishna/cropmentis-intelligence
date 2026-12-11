
import pandas as pd
import geopandas as gpd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

EXCEL = ROOT / "data/government_records/KOUKUNTLA_SURVEYWS_data(5).xlsx"
GIS = ROOT / "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"

OUTPUT = ROOT / "outputs/reports/subdivision_cross_reference.xlsx"


def clean(value):
    if pd.isna(value):
        return None
    return str(value).strip().replace(" ", "")


def parent(value):
    value = clean(value)
    return value.split("/")[0] if value else None


def main():
    df = pd.read_excel(EXCEL, dtype=str)
    gdf = gpd.read_file(GIS)

    # Preserve original subdivision identifiers
    df["parent_id"] = df["BaseSurveyNo"].map(clean)
    df["government_subdivision"] = df["SurveyNo"].map(clean)

    gdf["gis_subdivision"] = gdf["parcel_num"].map(clean)
    gdf["parent_id"] = gdf["gis_subdivision"].map(parent)

    # Only GIS identifiers with subdivision notation
    gis_sub = gdf[
        gdf["gis_subdivision"].str.contains("/", na=False)
    ].copy()

    results = []

    parents = sorted(
        set(df["parent_id"].dropna()) &
        set(gis_sub["parent_id"].dropna())
    )

    for p in parents:
        gov = df[df["parent_id"] == p]
        gis = gis_sub[gis_sub["parent_id"] == p]

        gov_ids = sorted(
            gov["government_subdivision"].dropna().unique()
        )
        gis_ids = sorted(
            gis["gis_subdivision"].dropna().unique()
        )

        results.append({
            "Parent_Survey": p,
            "Government_Record_Count": len(gov),
            "Government_Subdivision_Count": len(gov_ids),
            "Government_Subdivisions": ", ".join(gov_ids),
            "GIS_Polygon_Count": len(gis),
            "GIS_Subdivisions": ", ".join(gis_ids),
            "Status": "CROSS_REFERENCE_REQUIRED"
        })

    report = pd.DataFrame(results)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        report.to_excel(
            writer,
            sheet_name="Subdivision_Crosswalk",
            index=False
        )

    print("\n===== SUBDIVISION CROSS-REFERENCE =====")
    print("Parent surveys reviewed:", len(report))
    print(report.head(25).to_string(index=False))
    print("\nReport saved:", OUTPUT)


if __name__ == "__main__":
    main()
