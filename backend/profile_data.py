
import pandas as pd
import geopandas as gpd

excel = "data/government_records/KOUKUNTLA_SURVEYWS_data(5).xlsx"
gis_file = "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"

df = pd.read_excel(excel, dtype=str)
gdf = gpd.read_file(gis_file)

print("\n===== CROPMENTIS PROFILE =====")
print("Government records:", len(df))
print("GIS polygons:", len(gdf))

print("\n===== GOVERNMENT SURVEY EXAMPLES =====")
print(df[["BaseSurveyNo", "SurveyNo", "CropName"]].head(15).to_string(index=False))

print("\n===== GIS PARCEL EXAMPLES =====")
print(gdf[["parcel_num", "cropmentis_feature_id"]].head(15).to_string(index=False))

def normalize(value):
    if pd.isna(value):
        return None
    return str(value).strip().replace(" ", "").upper()

workbook_surveys = set(df["BaseSurveyNo"].dropna().map(normalize))
gis_surveys = set(gdf["parcel_num"].dropna().map(normalize))

print("\n===== IDENTIFIER MATCHING =====")
print("Workbook unique base surveys:", len(workbook_surveys))
print("GIS unique parcel identifiers:", len(gis_surveys))
print("Exact matches:", len(workbook_surveys & gis_surveys))
print("Workbook-only:", len(workbook_surveys - gis_surveys))
print("GIS-only:", len(gis_surveys - workbook_surveys))

print("\n===== PROFILE COMPLETE =====")
