import csv
import os

SOURCE = "outputs/reports/satellite_ai/cropmentis_parcel_satellite_features.csv"
OUTPUT = "outputs/reports/satellite_ai/cropmentis_field_verification_register.csv"

def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

with open(SOURCE, newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

results = []

for row in rows:
    dec = number(row["dec_mean_ndvi"])
    feb = number(row["feb_mean_ndvi"])
    change = number(row["ndvi_mean_change_feb_minus_dec"])
    dec_coverage = number(row["dec_valid_coverage_pct"])
    feb_coverage = number(row["feb_valid_coverage_pct"])

    if change is None:
        priority = "DATA REVIEW"
        reason = "Missing comparable NDVI values"
    elif dec_coverage is None or feb_coverage is None:
        priority = "DATA REVIEW"
        reason = "Missing coverage information"
    elif dec_coverage == 0 or feb_coverage == 0:
        priority = "DATA REVIEW"
        reason = "No valid satellite coverage on one date"
    elif dec_coverage < 50 or feb_coverage < 50:
        priority = "DATA REVIEW"
        reason = "Low satellite data coverage"
    elif abs(change) >= 0.25:
        priority = "HIGH"
        reason = "Large NDVI signal change"
    elif abs(change) >= 0.15:
        priority = "MEDIUM"
        reason = "Moderate NDVI signal change"
    else:
        priority = "STANDARD"
        reason = "Routine satellite monitoring"

    results.append({
        "cropmentis_feature_id": row["cropmentis_feature_id"],
        "survey_number": row["parcel_num"],
        "geometry_source": row["geometry_source"],
        "relative_assignment_score": row["relative_assignment_score"],
        "observed_signal_count": row["observed_signal_count"],
        "dec_mean_ndvi": row["dec_mean_ndvi"],
        "feb_mean_ndvi": row["feb_mean_ndvi"],
        "ndvi_change_feb_minus_dec": row["ndvi_mean_change_feb_minus_dec"],
        "dec_valid_coverage_pct": row["dec_valid_coverage_pct"],
        "feb_valid_coverage_pct": row["feb_valid_coverage_pct"],
        "dec_valid_pixels": row["dec_valid_pixels"],
        "feb_valid_pixels": row["feb_valid_pixels"],
        "data_quality_status": row["data_quality_status"],
        "verification_priority": priority,
        "verification_reason": reason,
        "government_crop_record_status": "NOT_JOINED",
        "field_verification_status": "PENDING",
    })

fields = list(results[0].keys())

with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(results)

print("CROPMENTIS FIELD VERIFICATION REGISTER CREATED")
print("Output:", OUTPUT)
print("Total parcels:", len(results))

print("\nPRIORITY SUMMARY")
for priority in ["HIGH", "MEDIUM", "STANDARD", "DATA REVIEW"]:
    count = sum(r["verification_priority"] == priority for r in results)
    print(priority + ":", count)

print("\nTOP 10 HIGH-PRIORITY PARCELS")
high = [r for r in results if r["verification_priority"] == "HIGH"]
high.sort(
    key=lambda r: abs(number(r["ndvi_change_feb_minus_dec"]) or 0),
    reverse=True
)

for r in high[:10]:
    print(
        r["cropmentis_feature_id"],
        "| Survey:", r["survey_number"],
        "| Change:", r["ndvi_change_feb_minus_dec"]
    )
