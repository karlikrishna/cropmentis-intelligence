
from pathlib import Path
import rasterio

folder = Path("data/satellite/downloads/2025-12-13")

for path in sorted(folder.glob("*.jp2")):
    print("\nFILE:", path.name)

    with rasterio.open(path) as src:
        print("CRS:", src.crs)
        print("Dimensions:", src.width, "x", src.height)
        print("Resolution:", src.res)
        print("Data type:", src.dtypes)
        print("NoData:", src.nodata)
        print("Bounds:", src.bounds)

print("\nVALIDATION COMPLETE")
