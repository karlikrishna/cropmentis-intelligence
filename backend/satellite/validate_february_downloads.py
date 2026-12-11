
from pathlib import Path
import rasterio

folder = Path("data/satellite/downloads/2026-02-04")

for tile in ["T43QGU", "T43QHU"]:
    for band in ["B04", "B08", "SCL"]:
        path = folder / f"{tile}_{band}.jp2"

        print(f"\nChecking {path}")

        if not path.exists():
            print("ERROR: File missing")
            continue

        try:
            with rasterio.open(path) as src:
                print("Status: OK")
                print("Dimensions:", src.width, "x", src.height)
                print("Resolution:", src.res)
                print("CRS:", src.crs)
                print("Data type:", src.dtypes[0])
                print("Bounds:", src.bounds)
        except Exception as error:
            print("ERROR:", error)

print("\nFEBRUARY VALIDATION COMPLETE")
