
from pathlib import Path
import time
import pandas as pd
import geopandas as gpd

from shapely.geometry import shape
from shapely.ops import unary_union
from pystac_client import Client
from pystac_client.exceptions import APIError

ROOT = Path(__file__).resolve().parents[2]

AOI_FILE = ROOT / "data/processed/satellite_assessment/kaukuntla_parent_satellite_candidates.geojson"

OUTPUT_DIR = ROOT / "outputs/reports/satellite_inventory"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CSV_OUTPUT = OUTPUT_DIR / "kaukuntla_sentinel2_inventory.csv"
EXCEL_OUTPUT = OUTPUT_DIR / "kaukuntla_sentinel2_inventory.xlsx"

WINDOWS = [
    ("Previous crop / land preparation", "2025-11-15", "2025-11-30"),
    ("Early transition", "2025-12-01", "2025-12-15"),
    ("Main sowing / early growth", "2025-12-20", "2026-01-10"),
    ("Mid-season development", "2026-02-01", "2026-02-28"),
    ("Late growth / pre-harvest", "2026-03-01", "2026-04-30")
]

COLUMNS = [
    "Search_Period", "Acquisition_Date_UTC", "Scene_ID",
    "Collection", "Platform", "Cloud_Cover_Percent",
    "Cloud_Category", "Product_Type", "Processing_Level",
    "Processing_Baseline", "EPSG", "MGRS_Tile"
]


def save_results(records):
    inventory = pd.DataFrame(records, columns=COLUMNS)

    if inventory.empty:
        return

    inventory = inventory.drop_duplicates(
        subset=["Scene_ID"]
    ).sort_values(
        ["Acquisition_Date_UTC", "Cloud_Cover_Percent"],
        na_position="last"
    )

    # Excel cannot store timezone-aware datetimes.
    # Convert UTC timestamps to timezone-naive UTC values.
    inventory["Acquisition_Date_UTC"] = (
        pd.to_datetime(
            inventory["Acquisition_Date_UTC"],
            utc=True
        ).dt.tz_localize(None)
    )

    # Save CSV.
    inventory.to_csv(CSV_OUTPUT, index=False)

    summary = (
        inventory.groupby("Search_Period")
        .agg(
            Scene_Count=("Scene_ID", "count"),
            Mean_Cloud_Cover=("Cloud_Cover_Percent", "mean"),
            Lowest_Cloud_Cover=("Cloud_Cover_Percent", "min"),
            Highest_Cloud_Cover=("Cloud_Cover_Percent", "max")
        )
        .reset_index()
    )

    # Save Excel.
    with pd.ExcelWriter(EXCEL_OUTPUT, engine="openpyxl") as writer:
        inventory.to_excel(
            writer,
            sheet_name="Scene_Inventory",
            index=False
        )

        summary.to_excel(
            writer,
            sheet_name="Period_Summary",
            index=False
        )

    print(f"Checkpoint saved successfully: {len(inventory)} scenes")


# Load assessment boundaries.
aoi = gpd.read_file(AOI_FILE).to_crs("EPSG:4326")

if aoi.empty:
    raise ValueError("Assessment boundary file is empty.")

aoi_union = unary_union(
    [g for g in aoi.geometry if g is not None and not g.is_empty]
)

bbox = list(aoi.total_bounds)

print("\nCROPMENTIS SENTINEL-2 INVENTORY")
print("--------------------------------")
print("Assessment geometries:", len(aoi))
print("Connecting to Copernicus STAC...")

catalog = Client.open(
    "https://stac.dataspace.copernicus.eu/v1/"
)

records = []
seen = set()

for period, start, end in WINDOWS:
    print(f"\nSearching: {period}")
    print(f"Dates: {start} to {end}")

    success = False

    for attempt in range(1, 5):
        try:
            search = catalog.search(
                collections=["sentinel-2-l2a"],
                bbox=bbox,
                datetime=f"{start}T00:00:00Z/{end}T23:59:59Z",
                max_items=1000
            )

            # Complete the catalogue retrieval before adding records.
            items = list(search.items())

            added = 0

            for item in items:
                if item.id in seen or not item.geometry:
                    continue

                footprint = shape(item.geometry)

                if not footprint.intersects(aoi_union):
                    continue

                props = item.properties
                cloud = props.get("eo:cloud_cover")
                acquisition = props.get("datetime")

                if cloud is None:
                    cloud_category = "Cloud metadata unavailable"
                elif cloud <= 10:
                    cloud_category = "Low scene cloud"
                elif cloud <= 30:
                    cloud_category = "Moderate scene cloud"
                else:
                    cloud_category = "High scene cloud"

                records.append({
                    "Search_Period": period,
                    "Acquisition_Date_UTC": pd.to_datetime(
                        acquisition, utc=True
                    ) if acquisition else pd.NaT,
                    "Scene_ID": item.id,
                    "Collection": item.collection_id,
                    "Platform": props.get("platform", ""),
                    "Cloud_Cover_Percent": cloud,
                    "Cloud_Category": cloud_category,
                    "Product_Type": props.get("s2:product_type", ""),
                    "Processing_Level": props.get("processing:level", ""),
                    "Processing_Baseline": props.get(
                        "s2:processing_baseline", ""
                    ),
                    "EPSG": props.get("proj:epsg", ""),
                    "MGRS_Tile": props.get("s2:mgrs_tile", "")
                })

                seen.add(item.id)
                added += 1

            print("Catalogue results:", len(items))
            print("New intersecting scenes:", added)

            save_results(records)
            success = True
            break

        except APIError as exc:
            print(f"Catalogue API error on attempt {attempt}: {exc}")

            if attempt < 4:
                wait = 20 * (2 ** (attempt - 1))
                print(f"Waiting {wait} seconds before retry...")
                time.sleep(wait)

        except Exception as exc:
            print(f"Unexpected error: {exc}")

            if attempt < 4:
                wait = 20 * (2 ** (attempt - 1))
                print(f"Waiting {wait} seconds before retry...")
                time.sleep(wait)

    if not success:
        print(f"Could not complete this window: {period}")
        print("Moving to the next window.")

    # Avoid sending requests too quickly.
    time.sleep(12)

print("\nINVENTORY RUN FINISHED")
print("----------------------")
print("Unique scenes saved:", len(seen))
print("CSV:", CSV_OUTPUT)
print("Excel:", EXCEL_OUTPUT)
print("Only catalogue metadata was retrieved; imagery was not downloaded.")
