import os
from pathlib import Path

import boto3
from dotenv import load_dotenv
from botocore.config import Config

load_dotenv()

access_key = os.getenv("CDSE_S3_ACCESS_KEY")
secret_key = os.getenv("CDSE_S3_SECRET_KEY")

if not access_key or not secret_key:
    raise RuntimeError("Copernicus credentials missing.")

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
        "S2A_MSIL2A_20251213T052241_N0511_R062_T43QGU_20251213T083109"
        ".SAFE/GRANULE/L2A_T43QGU_A054714_20251213T053046/IMG_DATA/"
    ),
    "T43QHU": (
        "S2A_MSIL2A_20251213T052241_N0511_R062_T43QHU_20251213T083109"
        ".SAFE/GRANULE/L2A_T43QHU_A054714_20251213T053046/IMG_DATA/"
    )
}

output = Path("data/satellite/downloads/2025-12-13_R062")
output.mkdir(parents=True, exist_ok=True)

for tile, product in products.items():
    for band, resolution in [
        ("B04", "R10m"),
        ("B08", "R10m"),
        ("SCL", "R20m")
    ]:
        size = "10m" if resolution == "R10m" else "20m"
        filename = f"{resolution}/{tile}_20251213T052241_{band}_{size}.jp2"
        key = base + product + filename
        destination = output / f"{tile}_{band}.jp2"

        print(f"Downloading {tile} {band}...")

        s3.download_file("eodata", key, str(destination))

        print("Saved:", destination, destination.stat().st_size, "bytes")

print("\nDECEMBER R062 DOWNLOAD COMPLETE")
