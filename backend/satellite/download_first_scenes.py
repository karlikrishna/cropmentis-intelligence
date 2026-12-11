
import os
from pathlib import Path

import boto3
from dotenv import load_dotenv
from botocore.config import Config

load_dotenv()

access_key = os.getenv("CDSE_S3_ACCESS_KEY")
secret_key = os.getenv("CDSE_S3_SECRET_KEY")

if not access_key or not secret_key:
    raise RuntimeError("Copernicus credentials missing. Check root .env file.")

s3 = boto3.client(
    "s3",
    endpoint_url="https://eodata.dataspace.copernicus.eu",
    aws_access_key_id=access_key,
    aws_secret_access_key=secret_key,
    region_name="default",
    config=Config(
        signature_version="s3v4",
        retries={"max_attempts": 5, "mode": "standard"}
    )
)

base = "Sentinel-2/MSI/L2A/2025/12/13/"

products = {
    "T43QGU": (
        "S2B_MSIL2A_20251213T051119_N0511_R019_T43QGU_20251213T071206"
        ".SAFE/GRANULE/L2A_T43QGU_A045805_20251213T052354/IMG_DATA/"
    ),
    "T43QHU": (
        "S2A_MSIL2A_20251213T052241_N0511_R062_T43QHU_20251213T083109"
        ".SAFE/GRANULE/L2A_T43QHU_A054714_20251213T053046/IMG_DATA/"
    )
}

bands = {
    "T43QGU": {
        "B04": "R10m/T43QGU_20251213T051119_B04_10m.jp2",
        "B08": "R10m/T43QGU_20251213T051119_B08_10m.jp2",
        "SCL": "R20m/T43QGU_20251213T051119_SCL_20m.jp2"
    },
    "T43QHU": {
        "B04": "R10m/T43QHU_20251213T052241_B04_10m.jp2",
        "B08": "R10m/T43QHU_20251213T052241_B08_10m.jp2",
        "SCL": "R20m/T43QHU_20251213T052241_SCL_20m.jp2"
    }
}

output = Path("data/satellite/downloads/2025-12-13")
output.mkdir(parents=True, exist_ok=True)

for tile, files in bands.items():
    for band, filename in files.items():
        key = base + products[tile] + filename
        destination = output / f"{tile}_{band}.jp2"

        if destination.exists() and destination.stat().st_size > 0:
            print("Already downloaded:", destination)
            continue

        print(f"Downloading {tile} {band}...")

        s3.download_file("eodata", key, str(destination))

        print("Saved:", destination)

print("\nFIRST SCENE DOWNLOAD COMPLETE")
