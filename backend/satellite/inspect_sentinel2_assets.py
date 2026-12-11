
import pandas as pd
import re
from pystac_client import Client

CSV = "outputs/reports/satellite_inventory/kaukuntla_sentinel2_inventory.csv"
STAC_URL = "https://stac.dataspace.copernicus.eu/v1/"

df = pd.read_csv(CSV)

df["Date"] = pd.to_datetime(
    df["Acquisition_Date_UTC"], utc=True
).dt.strftime("%Y-%m-%d")

df["MGRS_Tile"] = df["Scene_ID"].astype(str).str.extract(
    r"(T\d{2}[A-Z]{3})"
)

# Inspect two representative dates, both with matching tile coverage
target_dates = ["2025-12-13", "2026-02-04"]
selected = df[df["Date"].isin(target_dates)].copy()

print("\nSELECTED PRODUCTS")
columns = [
    c for c in [
        "Date", "Scene_ID", "MGRS_Tile",
        "Cloud_Cover_Percent", "Acquisition_Date_UTC"
    ] if c in selected.columns
]
print(selected[columns].sort_values(["Date", "MGRS_Tile"]).to_string(index=False))

client = Client.open(STAC_URL)

for _, row in selected.iterrows():
    scene_id = str(row["Scene_ID"])

    print("\n" + "=" * 90)
    print("DATE:", row["Date"])
    print("TILE:", row["MGRS_Tile"])
    print("SCENE:", scene_id)

    try:
        search = client.search(
            collections=["sentinel-2-l2a"],
            ids=[scene_id]
        )
        items = list(search.items())

        if not items:
            print("SCENE NOT FOUND IN STAC")
            continue

        item = items[0]

        print("ITEM ID:", item.id)
        print("DATETIME:", item.datetime)
        print("BBOX:", item.bbox)
        print("GEOMETRY:", item.geometry)

        print("\nASSETS:")
        for key, asset in item.assets.items():
            print("\nAsset key:", key)
            print("Title:", asset.title)
            print("Media type:", asset.media_type)
            print("Roles:", asset.roles)
            print("EO bands:", asset.extra_fields.get("eo:bands"))
            print("Raster bands:", asset.extra_fields.get("raster:bands"))
            print("Projection shape:", asset.extra_fields.get("proj:shape"))
            print("Projection transform:", asset.extra_fields.get("proj:transform"))
            print("Projection code:", asset.extra_fields.get("proj:code"))

    except Exception as exc:
        print("ERROR:", repr(exc))
