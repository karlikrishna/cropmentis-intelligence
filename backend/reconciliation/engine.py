
import pandas as pd
import geopandas as gpd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

EXCEL = ROOT / "data/government_records/KOUKUNTLA_SURVEYWS_data(5).xlsx"
GIS = ROOT / "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
OUTPUT = ROOT / "outputs/reports/kaukuntla_reconciliation.xlsx"

def normalize(value):
    if pd.isna(value):
        return None
    return str(value).strip().replace(" ", "").upper()

def parent_identifier(value):
    value = normalize(value)
    if not value:
        return None
    return value.split("/")[0]

def main():
    df = pd.read_excel(EXCEL, dtype=str)
    gdf = gpd.read_file(GIS)

    # Preserve original source identifiers
    df["normalized_base"] = df["BaseSurveyNo"].map(normalize)
    df["normalized_subsurvey"] = df["SurveyNo"].map(normalize)
    gdf["normalized_parcel"] = gdf["parcel_num"].map(normalize)

    workbook_ids = set(df["normalized_base"].dropna())
    gis_ids = set(gdf["normalized_parcel"].dropna())

    exact_ids = workbook_ids & gis_ids
    workbook_only = workbook_ids - gis_ids
    gis_only = gis_ids - workbook_ids

    # Candidate parent relationships are NOT confirmed matches
    gdf["candidate_parent"] = gdf["normalized_parcel"].map(
        parent_identifier
    )

    parent_candidates = gdf[
        gdf["candidate_parent"].isin(workbook_only)
    ].copy()

    # Remove personal identifiers from reports
    safe_columns = [
        "FinYear", "Season", "District", "Mandal", "Village",
        "BaseSurveyNo", "SurveyNo", "SurveyExtent",
        "Survey_Acres", "Survey_Guntas",
        "Current_Standing_Crop", "NoCrop", "CropType",
        "CropName", "CropVarietyName",
        "CropSown_Acres", "CropSown_Guntas",
        "SowingWeek", "CurrentCrop_Apprx_HarvestDate",
        "PreviousCropName", "PreviousCrop_HarvestDate"
    ]

    safe_columns = [c for c in safe_columns if c in df.columns]

    exact_records = df[
        df["normalized_base"].isin(exact_ids)
    ][safe_columns].copy()

    unmatched_records = df[
        df["normalized_base"].isin(workbook_only)
    ][safe_columns].copy()

    gis_columns = [
        "cropmentis_feature_id", "parcel_num",
        "district", "mandal", "village",
        "geometry_source", "relative_assignment_score",
        "satellite_pattern_id"
    ]

    gis_columns = [c for c in gis_columns if c in gdf.columns]

    matched_gis = gdf[
        gdf["normalized_parcel"].isin(exact_ids)
    ][gis_columns].copy()

    unmatched_gis = gdf[
        gdf["normalized_parcel"].isin(gis_only)
    ][gis_columns].copy()

    candidates = parent_candidates[gis_columns].copy()
    candidates["candidate_parent"] = parent_candidates[
        "candidate_parent"
    ].values
    candidates["status"] = "REVIEW_REQUIRED"

    summary = pd.DataFrame({
        "Metric": [
            "Government records",
            "GIS polygons",
            "Unique workbook base surveys",
            "Unique GIS parcel identifiers",
            "Exact identifier matches",
            "Workbook-only identifiers",
            "GIS-only identifiers",
            "Parent candidates requiring review"
        ],
        "Value": [
            len(df), len(gdf),
            len(workbook_ids), len(gis_ids),
            len(exact_ids), len(workbook_only),
            len(gis_only), len(candidates)
        ]
    })

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Summary", index=False)
        exact_records.to_excel(
            writer, sheet_name="Exact_Matched_Records", index=False
        )
        matched_gis.to_excel(
            writer, sheet_name="Exact_Matched_GIS", index=False
        )
        unmatched_records.to_excel(
            writer, sheet_name="Workbook_Only", index=False
        )
        unmatched_gis.to_excel(
            writer, sheet_name="GIS_Only", index=False
        )
        candidates.to_excel(
            writer, sheet_name="Parent_Candidates", index=False
        )

    print("\nCROPMENTIS RECONCILIATION COMPLETE")
    print(summary.to_string(index=False))
    print("\nReport saved:", OUTPUT)

if __name__ == "__main__":
    main()
