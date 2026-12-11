
from pathlib import Path
import numpy as np
import rasterio

folder = Path("data/satellite/downloads/2025-12-13")

for tile in ["T43QGU", "T43QHU"]:
    path = folder / f"{tile}_SCL.jp2"

    with rasterio.open(path) as src:
        data = src.read(1)
        values, counts = np.unique(data, return_counts=True)

        print(f"\n{tile} SCL classes")
        for value, count in zip(values, counts):
            print(f"Class {value}: {count:,} pixels")

print("\nSCL INSPECTION COMPLETE")
