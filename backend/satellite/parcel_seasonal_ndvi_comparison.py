
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.mask import mask
from rasterio.features import geometry_mask


# --------------------------------------------------
# 1. INPUTS
# --------------------------------------------------

aoi_file = Path(
    "data/processed/satellite_assessment/"
    "kaukuntla_parent_satellite_candidates.geojson"
)

december_file = Path(
    "outputs/maps/ndvi/2025-12-13/T43QGU_NDVI.tif"
)

february_file = Path(
    "outputs/maps/ndvi/2026-02-04/T43QGU_NDVI.tif"
)

output_folder = Path(
    "outputs/reports/parcel_ndvi_comparison"
)
output_folder.mkdir(parents=True, exist_ok=True)

# Analytical tolerance, not a crop-health threshold.
similarity_threshold = 0.02


# --------------------------------------------------
# 2. LOAD PARCEL GEOMETRIES
# --------------------------------------------------

print("Loading Kaukuntla assessment geometries...")

aoi = gpd.read_file(aoi_file)

if aoi.empty:
    raise ValueError("No assessment geometries found.")

if "parcel_num" not in aoi.columns:
    print("Warning: parcel_num field not found.")

print("Assessment features:", len(aoi))


# --------------------------------------------------
# 3. EXTRACT NDVI STATISTICS PER GEOMETRY
# --------------------------------------------------

def extract_statistics(raster_path, geometries):
    results = []

    with rasterio.open(raster_path) as src:

        if src.crs is None:
            raise ValueError(f"Missing CRS: {raster_path}")

        for position, geometry in enumerate(geometries):

            if geometry is None or geometry.is_empty:
                results.append({
                    "valid_pixels": 0,
                    "inside_pixels": 0,
                    "valid_coverage_pct": np.nan,
                    "mean_ndvi": np.nan,
                    "median_ndvi": np.nan,
                    "min_ndvi": np.nan,
                    "max_ndvi": np.nan
                })
                continue

            geom = geometry.__geo_interface__

            try:
                clipped, transform = mask(
                    src,
                    [geom],
                    crop=True,
                    filled=False
                )

                values = clipped[0]

                inside = geometry_mask(
                    [geom],
                    out_shape=values.shape,
                    transform=transform,
                    invert=True
                )

                raw_values = np.asarray(
                    np.ma.getdata(values),
                    dtype="float32"
                )

                invalid = np.ma.getmaskarray(values)

                valid = (
                    inside
                    & ~invalid
                    & np.isfinite(raw_values)
                )

                if src.nodata is not None:
                    valid &= raw_values != src.nodata

                selected = raw_values[valid]

                inside_count = int(inside.sum())
                valid_count = int(len(selected))

                if valid_count == 0:
                    results.append({
                        "valid_pixels": 0,
                        "inside_pixels": inside_count,
                        "valid_coverage_pct": 0.0,
                        "mean_ndvi": np.nan,
                        "median_ndvi": np.nan,
                        "min_ndvi": np.nan,
                        "max_ndvi": np.nan
                    })
                    continue

                results.append({
                    "valid_pixels": valid_count,
                    "inside_pixels": inside_count,
                    "valid_coverage_pct": (
                        valid_count / inside_count * 100
                        if inside_count else np.nan
                    ),
                    "mean_ndvi": float(selected.mean()),
                    "median_ndvi": float(np.median(selected)),
                    "min_ndvi": float(selected.min()),
                    "max_ndvi": float(selected.max())
                })

            except ValueError:
                results.append({
                    "valid_pixels": 0,
                    "inside_pixels": 0,
                    "valid_coverage_pct": np.nan,
                    "mean_ndvi": np.nan,
                    "median_ndvi": np.nan,
                    "min_ndvi": np.nan,
                    "max_ndvi": np.nan
                })

            if (position + 1) % 50 == 0:
                print(
                    f"Processed {position + 1} "
                    f"of {len(geometries)} geometries"
                )

    return pd.DataFrame(results)


# --------------------------------------------------
# 4. PREPARE GEOMETRIES IN RASTER CRS
# --------------------------------------------------

with rasterio.open(december_file) as dec_src, \
     rasterio.open(february_file) as feb_src:

    if dec_src.crs != feb_src.crs:
        raise ValueError("December and February CRS do not match.")

    if dec_src.transform != feb_src.transform:
        raise ValueError(
            "Raster grids do not align. "
            "Stop before comparing pixels."
        )

    if dec_src.width != feb_src.width or \
       dec_src.height != feb_src.height:
        raise ValueError("Raster dimensions do not match.")

    raster_crs = dec_src.crs

aoi = aoi.to_crs(raster_crs)

geometries = list(aoi.geometry)


# --------------------------------------------------
# 5. EXTRACT BOTH OBSERVATIONS
# --------------------------------------------------

print("\nExtracting December NDVI...")
december = extract_statistics(
    december_file,
    geometries
)

print("\nExtracting February NDVI...")
february = extract_statistics(
    february_file,
    geometries
)


# --------------------------------------------------
# 6. BUILD COMPARISON TABLE
# --------------------------------------------------

report = pd.DataFrame()

report["feature_index"] = list(range(len(aoi)))

# Include non-personal parcel reference fields if present.
for field in ["parcel_num", "cropmentis_data"]:
    if field in aoi.columns:
        report[field] = aoi[field].values

report["area_hectares"] = (
    aoi.geometry.area.values / 10000
)

for column in december.columns:
    report[f"dec_{column}"] = december[column].values

for column in february.columns:
    report[f"feb_{column}"] = february[column].values

report["mean_ndvi_change"] = (
    report["feb_mean_ndvi"] - report["dec_mean_ndvi"]
)

report["median_ndvi_change"] = (
    report["feb_median_ndvi"] - report["dec_median_ndvi"]
)


# --------------------------------------------------
# 7. ASSIGN DESCRIPTIVE CHANGE STATUS
# --------------------------------------------------

def classify_change(value):
    if pd.isna(value):
        return "Insufficient valid data"

    if value > similarity_threshold:
        return "Higher vegetation signal"

    if value < -similarity_threshold:
        return "Lower vegetation signal"

    return "Similar vegetation signal"


report["vegetation_signal_status"] = (
    report["mean_ndvi_change"].apply(classify_change)
)

report["interpretation_note"] = (
    "NDVI change is a vegetation signal, not confirmed crop identity "
    "or proof of crop health."
)


# --------------------------------------------------
# 8. EXPORT CSV AND EXCEL
# --------------------------------------------------

csv_file = output_folder / "kaukuntla_parcel_ndvi_comparison.csv"
excel_file = output_folder / "kaukuntla_parcel_ndvi_comparison.xlsx"

report.to_csv(csv_file, index=False)

with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
    report.to_excel(
        writer,
        sheet_name="Parcel Comparison",
        index=False
    )

    summary = (
        report["vegetation_signal_status"]
        .value_counts()
        .rename_axis("Status")
        .reset_index(name="Feature Count")
    )

    summary.to_excel(
        writer,
        sheet_name="Status Summary",
        index=False
    )

print("\n-------------------------------------")
print("PARCEL SEASONAL COMPARISON COMPLETE")
print("-------------------------------------")

print("Total geometries:", len(report))
print("\nStatus summary:")
print(report["vegetation_signal_status"].value_counts())

print("\nAverage December NDVI:",
      round(report["dec_mean_ndvi"].mean(), 4))

print("Average February NDVI:",
      round(report["feb_mean_ndvi"].mean(), 4))

print("\nCSV:", csv_file)
print("Excel:", excel_file)
