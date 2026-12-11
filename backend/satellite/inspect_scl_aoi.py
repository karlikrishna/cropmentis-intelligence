
from pathlib import Path
import numpy as np
import geopandas as gpd
import rasterio
from rasterio.features import geometry_mask

aoi_path = "data/processed/satellite_assessment/kaukuntla_parent_satellite_candidates.geojson"
folder = Path("data/satellite/downloads/2025-12-13")

aoi = gpd.read_file(aoi_path).to_crs("EPSG:32643")
geometries = [g for g in aoi.geometry if g is not None and not g.is_empty]

for tile in ["T43QGU", "T43QHU"]:
    path = folder / f"{tile}_SCL.jp2"

    with rasterio.open(path) as src:
        inside = geometry_mask(
            geometries,
            out_shape=(src.height, src.width),
            transform=src.transform,
            invert=True
        )

        scl = src.read(1)
        values, counts = np.unique(scl[inside], return_counts=True)
        total = counts.sum()

        print(f"\n{tile} — SCL INSIDE FARM BOUNDARIES")
        print("Pixels inside AOI:", f"{total:,}")

        for value, count in zip(values, counts):
            print(
                f"Class {value}: {count:,} pixels "
                f"({count / total * 100:.2f}%)"
            )

print("\nAOI SCL INSPECTION COMPLETE")
