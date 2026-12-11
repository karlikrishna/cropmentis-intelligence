import os
import boto3
from dotenv import load_dotenv
from botocore.config import Config
from botocore.exceptions import ClientError

load_dotenv()

s3 = boto3.client(
    "s3",
    endpoint_url="https://eodata.dataspace.copernicus.eu",
    aws_access_key_id=os.getenv("CDSE_S3_ACCESS_KEY"),
    aws_secret_access_key=os.getenv("CDSE_S3_SECRET_KEY"),
    region_name="default",
    config=Config(
        signature_version="s3v4",
        retries={"max_attempts": 3, "mode": "standard"}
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

for tile, product in products.items():
    print(f"\nChecking {tile} R062 product")

    for band, resolution in [
        ("B04", "R10m"),
        ("B08", "R10m"),
        ("SCL", "R20m")
    ]:
        filename = f"{resolution}/{tile}_20251213T052241_{band}_{'10m' if resolution == 'R10m' else '20m'}.jp2"
        key = base + product + filename

        try:
            response = s3.head_object(Bucket="eodata", Key=key)
            print(band, "AVAILABLE", response.get("ContentLength"))
        except ClientError as error:
            print(band, "NOT VERIFIED", error.response.get("Error", {}).get("Code"))
