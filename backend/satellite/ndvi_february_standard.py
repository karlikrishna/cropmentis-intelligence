from pathlib import Path
import numpy as np
import geopandas as gpd
import rasterio
from rasterio.mask import mask
from rasterio.warp import reproject, Resampling

date_folder = Path("data/satellite/downloads/2026-02-04")
output = Path("outputs/satellite_ai/ndvi/2026-02-04_R062")
output.mkdir(parents=True, exist_ok=True)

gdf = gpd.read_file(
    "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
).to_crs("EPSG:32643")

geometries = [
    geom.__geo_interface__
    for geom in gdf.geometry
    if geom is not None and not geom.is_empty
]

valid_scl = [4, 5, 6]

for tile in ["T43QGU", "T43QHU"]:
    print(f"\nProcessing {tile}")

    with rasterio.open(date_folder / f"{tile}_B04.jp2") as red_src, \
         rasterio.open(date_folder / f"{tile}_B08.jp2") as nir_src, \
         rasterio.open(date_folder / f"{tile}_SCL.jp2") as scl_src:

        if red_src.transform != nir_src.transform:
            raise ValueError(f"{tile}: B04/B08 grids do not match")

        if red_src.crs != nir_src.crs:
            raise ValueError(f"{tile}: B04/B08 CRS mismatch")

        red_ma, transform = mask(
            red_src, geometries, crop=True, filled=False
        )
        nir_ma, _ = mask(
            nir_src, geometries, crop=True, filled=False
        )

        red_ma = red_ma[0]
        nir_ma = nir_ma[0]

        source_valid = (
            ~np.ma.getmaskarray(red_ma)
            & ~np.ma.getmaskarray(nir_ma)
        )

        red = red_ma.filled(0).astype("float32")
        nir = nir_ma.filled(0).astype("float32")

        scl = np.zeros(red.shape, dtype="uint8")

        reproject(
            source=rasterio.band(scl_src, 1),
            destination=scl,
            src_transform=scl_src.transform,
            src_crs=scl_src.crs,
            dst_transform=transform,
            dst_crs=red_src.crs,
            resampling=Resampling.nearest
        )

        denominator = nir + red

        valid = (
            source_valid
            & np.isin(scl, valid_scl)
            & (red > 0)
            & (nir > 0)
            & (denominator > 0)
        )

        ndvi = np.full(red.shape, -9999, dtype="float32")
        ndvi[valid] = (
            (nir[valid] - red[valid]) / denominator[valid]
        )

        profile = red_src.profile.copy()
        profile.update(
            driver="GTiff",
            height=ndvi.shape[0],
            width=ndvi.shape[1],
            count=1,
            dtype="float32",
            transform=transform,
            nodata=-9999,
            compress="deflate"
        )

        output_file = output / f"{tile}_NDVI.tif"

        with rasterio.open(output_file, "w", **profile) as dst:
            dst.write(ndvi, 1)

        values = ndvi[valid]

        print("Valid pixels:", len(values))
        print("Mean NDVI:", round(float(values.mean()), 4))
        print("Median NDVI:", round(float(np.median(values)), 4))
        print("Minimum NDVI:", round(float(values.min()), 4))
        print("Maximum NDVI:", round(float(values.max()), 4))
        print("Saved:", output_file)

print("\nFEBRUARY STANDARD NDVI COMPLETE")
