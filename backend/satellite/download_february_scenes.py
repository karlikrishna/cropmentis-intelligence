
import os
from pathlib import Path

import boto3
from dotenv import load_dotenv
from botocore.config import Config

load_dotenv()

s3 = boto3.client(
    "s3",
    endpoint_url="https://eodata.dataspace.copernicus.eu",
    aws_access_key_id=os.getenv("CDSE_S3_ACCESS_KEY"),
    aws_secret_access_key=os.getenv("CDSE_S3_SECRET_KEY"),
    region_name="default",
    config=Config(
        signature_version="s3v4",
        retries={"max_attempts": 5, "mode": "standard"}
    )
)

base = "Sentinel-2/MSI/L2A/2026/02/04/"

products = {
    "T43QGU": (
        "S2B_MSIL2A_20260204T051919_N0512_R062_T43QGU_20260204T090926"
        ".SAFE/GRANULE/L2A_T43QGU_A046563_20260204T052956/IMG_DATA/"
    ),
    "T43QHU": (
        "S2B_MSIL2A_20260204T051919_N0512_R062_T43QHU_20260204T090926"
        ".SAFE/GRANULE/L2A_T43QHU_A046563_20260204T052956/IMG_DATA/"
    )
}

bands = {
    "B04": "R10m/{tile}_20260204T051919_B04_10m.jp2",
    "B08": "R10m/{tile}_20260204T051919_B08_10m.jp2",
    "SCL": "R20m/{tile}_20260204T051919_SCL_20m.jp2"
}

output = Path("data/satellite/downloads/2026-02-04")
output.mkdir(parents=True, exist_ok=True)

for tile, product in products.items():
    for band, filename in bands.items():
        key = base + product + filename.format(tile=tile)
        destination = output / f"{tile}_{band}.jp2"

        if destination.exists() and destination.stat().st_size > 0:
            print("Already downloaded:", destination)
            continue

        print(f"Downloading {tile} {band}...")
        s3.download_file("eodata", key, str(destination))
        print("Saved:", destination)

print("\nFEBRUARY DOWNLOAD COMPLETE")
