import json
import csv
import os
from collections import Counter

GIS_FILE = "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
REGISTER_FILE = "outputs/reports/satellite_ai/cropmentis_field_verification_register.csv"
OUTPUT_FILE = "outputs/reports/satellite_ai/cropmentis_parcel_verification_map.geojson"

# Load verification register
with open(REGISTER_FILE, newline="", encoding="utf-8") as f:
    register_rows = list(csv.DictReader(f))

register = {
    row["cropmentis_feature_id"]: row
    for row in register_rows
}

# Load original GIS file
with open(GIS_FILE, encoding="utf-8") as f:
    geojson = json.load(f)

priority_colors = {
    "HIGH": "#e53935",
    "MEDIUM": "#fb8c00",
    "STANDARD": "#43a047",
    "DATA REVIEW": "#757575",
}

matched = 0
unmatched = 0
counts = Counter()

for feature in geojson["features"]:
    properties = feature.setdefault("properties", {})
    feature_id = properties.get("cropmentis_feature_id")

    row = register.get(feature_id)

    if row is None:
        unmatched += 1
        properties["verification_priority"] = "UNMATCHED"
        properties["verification_color"] = "#9e9e9e"
        continue

    matched += 1
    priority = row["verification_priority"]
    counts[priority] += 1

    properties.update({
        "verification_priority": priority,
        "verification_reason": row["verification_reason"],
        "verification_color": priority_colors.get(priority, "#9e9e9e"),
        "dec_mean_ndvi": row["dec_mean_ndvi"],
        "feb_mean_ndvi": row["feb_mean_ndvi"],
        "ndvi_change_feb_minus_dec": row["ndvi_change_feb_minus_dec"],
        "dec_valid_coverage_pct": row["dec_valid_coverage_pct"],
        "feb_valid_coverage_pct": row["feb_valid_coverage_pct"],
        "field_verification_status": row["field_verification_status"],
        "government_crop_record_status": row["government_crop_record_status"],
    })

os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(geojson, f, ensure_ascii=False)

print("\nCROPMENTIS PARCEL VERIFICATION MAP CREATED")
print("Output:", OUTPUT_FILE)
print("GIS features:", len(geojson["features"]))
print("Matched features:", matched)
print("Unmatched features:", unmatched)

print("\nPRIORITY COUNTS")
for priority in ["HIGH", "MEDIUM", "STANDARD", "DATA REVIEW"]:
    print(priority + ":", counts[priority])

print("\nGEOMETRY TYPE COUNTS")
print(Counter(
    feature.get("geometry", {}).get("type", "MISSING")
    for feature in geojson["features"]
))
