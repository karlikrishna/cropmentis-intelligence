from pathlib import Path
import argparse

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from rasterio.windows import Window


def extract_features(input_dir, output_dir, block_size=512):
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    dates = sorted(p.name for p in input_dir.iterdir() if p.is_dir())

    for date in dates:
        date_dir = input_dir / date

        for red_path in sorted(date_dir.glob("*_B04.jp2")):
            tile = red_path.name.replace("_B04.jp2", "")
            nir_path = date_dir / f"{tile}_B08.jp2"
            scl_path = date_dir / f"{tile}_SCL.jp2"

            if not nir_path.exists() or not scl_path.exists():
                print(f"Skipping {date}/{tile}: missing required band")
                continue

            output = output_dir / date / f"{tile}_NDVI_masked.tif"
            output.parent.mkdir(parents=True, exist_ok=True)

            print(f"\nProcessing {date} | {tile}", flush=True)

            with rasterio.open(red_path) as red_src, \
                 rasterio.open(nir_path) as nir_src, \
                 rasterio.open(scl_path) as scl_src:

                if (
                    red_src.crs != nir_src.crs
                    or red_src.transform != nir_src.transform
                    or red_src.shape != nir_src.shape
                ):
                    raise ValueError(f"B04/B08 alignment mismatch: {date}/{tile}")

                profile = red_src.profile.copy()
                profile.update(
                    driver="GTiff",
                    dtype="float32",
                    count=1,
                    nodata=-9999.0,
                    compress="deflate",
                    predictor=3,
                    tiled=True,
                    blockxsize=512,
                    blockysize=512,
                )

                # Present SCL on the exact 10 m Red/NIR grid.
                with WarpedVRT(
                    scl_src,
                    crs=red_src.crs,
                    transform=red_src.transform,
                    width=red_src.width,
                    height=red_src.height,
                    resampling=Resampling.nearest,
                ) as scl_aligned:

                    valid_count = 0
                    ndvi_sum = 0.0
                    ndvi_min = float("inf")
                    ndvi_max = float("-inf")

                    with rasterio.open(output, "w", **profile) as dst:
                        for row in range(0, red_src.height, block_size):
                            for col in range(0, red_src.width, block_size):
                                height = min(block_size, red_src.height - row)
                                width = min(block_size, red_src.width - col)
                                window = Window(col, row, width, height)

                                red = red_src.read(
                                    1, window=window
                                ).astype(np.float32)

                                nir = nir_src.read(
                                    1, window=window
                                ).astype(np.float32)

                                scl = scl_aligned.read(
                                    1, window=window
                                )

                                denominator = nir + red

                                valid = (
                                    (red > 0)
                                    & (nir > 0)
                                    & (denominator > 0)
                                    & ~np.isin(
                                        scl, [0, 1, 3, 8, 9, 10, 11]
                                    )
                                )

                                block_ndvi = np.full(
                                    red.shape, -9999.0, dtype=np.float32
                                )

                                np.divide(
                                    nir - red,
                                    denominator,
                                    out=block_ndvi,
                                    where=valid,
                                )

                                if valid.any():
                                    values = block_ndvi[valid]
                                    valid_count += int(values.size)
                                    ndvi_sum += float(values.sum(dtype=np.float64))
                                    ndvi_min = min(ndvi_min, float(values.min()))
                                    ndvi_max = max(ndvi_max, float(values.max()))

                                dst.write(block_ndvi, 1, window=window)

                                del red, nir, scl, denominator
                                del valid, block_ndvi

            if valid_count:
                print(f"Created: {output}", flush=True)
                print(f"Valid pixels: {valid_count:,}")
                print(f"Mean NDVI: {ndvi_sum / valid_count:.4f}")
                print(f"Minimum NDVI: {ndvi_min:.4f}")
                print(f"Maximum NDVI: {ndvi_max:.4f}")
            else:
                print(f"WARNING: No valid pixels found for {date}/{tile}")

    print("\nSatellite feature extraction finished.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/satellite/downloads")
    parser.add_argument("--output", default="outputs/satellite_ai/ndvi")
    parser.add_argument("--block-size", type=int, default=512)
    args = parser.parse_args()

    extract_features(args.input, args.output, args.block_size)
