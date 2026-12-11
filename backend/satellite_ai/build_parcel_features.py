from pathlib import Path
import csv
import numpy as np
import geopandas as gpd
import rasterio
from rasterio.mask import mask

GIS = Path("data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson")

RASTERS = {
    "dec": Path(
        "outputs/satellite_ai/ndvi/2025-12-13_R062/T43QGU_NDVI.tif"
    ),
    "feb": Path(
        "outputs/satellite_ai/ndvi/2026-02-04_R062/T43QGU_NDVI.tif"
    )
}

OUTPUT = Path(
    "outputs/reports/satellite_ai/cropmentis_parcel_satellite_features.csv"
)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

gdf = gpd.read_file(GIS)

required = ["cropmentis_feature_id", "parcel_num", "geometry"]
missing = [field for field in required if field not in gdf.columns]

if missing:
    raise ValueError(f"Missing GIS fields: {missing}")

gdf = gdf.to_crs("EPSG:32643")

if gdf["cropmentis_feature_id"].duplicated().any():
    raise ValueError("Duplicate Cropmentis feature IDs found")

datasets = {}

for date, path in RASTERS.items():
    if not path.exists():
        raise FileNotFoundError(path)

    src = rasterio.open(path)

    if src.crs.to_epsg() != 32643:
        raise ValueError(f"{date}: unexpected CRS {src.crs}")

    datasets[date] = src

    print(
        date,
        "| raster size:", src.width, "x", src.height,
        "| resolution:", src.res
    )

fields = [
    "cropmentis_feature_id",
    "parcel_num",
    "geometry_source",
    "relative_assignment_score",
    "observed_signal_count",
    "valid_month_profile_features",
]

for date in ["dec", "feb"]:
    fields += [
        f"{date}_mean_ndvi",
        f"{date}_median_ndvi",
        f"{date}_min_ndvi",
        f"{date}_max_ndvi",
        f"{date}_std_ndvi",
        f"{date}_valid_pixels",
        f"{date}_total_pixels",
        f"{date}_valid_coverage_pct",
    ]

fields += [
    "ndvi_mean_change_feb_minus_dec",
    "data_quality_status",
]

rows = []

for index, feature in gdf.iterrows():
    geom = feature.geometry

    if geom is None or geom.is_empty:
        continue

    record = {
        "cropmentis_feature_id": feature["cropmentis_feature_id"],
        "parcel_num": feature["parcel_num"],
        "geometry_source": feature.get("geometry_source", ""),
        "relative_assignment_score": feature.get(
            "relative_assignment_score", ""
        ),
        "observed_signal_count": feature.get(
            "observed_signal_count", ""
        ),
        "valid_month_profile_features": feature.get(
            "valid_month_profile_features", ""
        ),
    }

    for date, src in datasets.items():
        try:
            result, _ = mask(
                src,
                [geom.__geo_interface__],
                crop=True,
                filled=False,
                all_touched=False,
            )

            masked = result[0]
            values = masked.data.astype("float32")
            inside = ~np.ma.getmaskarray(masked)

            valid = (
                inside
                & np.isfinite(values)
                & (values != src.nodata)
            )

            valid_values = values[valid]
            valid_count = int(valid.sum())
            total_count = int(inside.sum())

            coverage = (
                valid_count / total_count * 100
                if total_count else 0
            )

            record[f"{date}_valid_pixels"] = valid_count
            record[f"{date}_total_pixels"] = total_count
            record[f"{date}_valid_coverage_pct"] = round(
                coverage, 2
            )

            if valid_count:
                record[f"{date}_mean_ndvi"] = round(
                    float(valid_values.mean()), 5
                )
                record[f"{date}_median_ndvi"] = round(
                    float(np.median(valid_values)), 5
                )
                record[f"{date}_min_ndvi"] = round(
                    float(valid_values.min()), 5
                )
                record[f"{date}_max_ndvi"] = round(
                    float(valid_values.max()), 5
                )
                record[f"{date}_std_ndvi"] = round(
                    float(valid_values.std()), 5
                )
            else:
                for metric in [
                    "mean_ndvi", "median_ndvi", "min_ndvi",
                    "max_ndvi", "std_ndvi"
                ]:
                    record[f"{date}_{metric}"] = ""

        except Exception as error:
            raise RuntimeError(
                f"Failed processing {record['cropmentis_feature_id']} "
                f"for {date}: {error}"
            ) from error

    dec_mean = record.get("dec_mean_ndvi")
    feb_mean = record.get("feb_mean_ndvi")

    if dec_mean != "" and feb_mean != "":
        record["ndvi_mean_change_feb_minus_dec"] = round(
            feb_mean - dec_mean, 5
        )
    else:
        record["ndvi_mean_change_feb_minus_dec"] = ""

    if (
        record.get("dec_valid_coverage_pct", 0) < 50
        or record.get("feb_valid_coverage_pct", 0) < 50
    ):
        record["data_quality_status"] = "LOW_VALID_COVERAGE"
    else:
        record["data_quality_status"] = "USABLE_FOR_REVIEW"

    rows.append(record)

for src in datasets.values():
    src.close()

with OUTPUT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

print("\nPARCEL FEATURE EXTRACTION COMPLETE")
print("GIS features processed:", len(rows))
print("Output:", OUTPUT)

print("\nQuality summary:")
for status in sorted(set(r["data_quality_status"] for r in rows)):
    print(
        status,
        sum(r["data_quality_status"] == status for r in rows)
    )
