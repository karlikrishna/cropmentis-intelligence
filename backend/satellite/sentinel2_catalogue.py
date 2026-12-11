
from pathlib import Path
from datetime import date
import json

import geopandas as gpd
from pystac_client import Client

# ==========================================
# CROPMENTIS - SENTINEL-2 SCENE DISCOVERY
# ==========================================

ROOT = Path(__file__).resolve().parents[2]

GIS_FILE = (
    ROOT / "data" / "gis_boundaries"
    / "Cropmentis_Kaukuntla_Existing_GIS.geojson"
)

OUTPUT_DIR = ROOT / "data" / "satellite"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_JSON = OUTPUT_DIR / "kaukuntla_sentinel2_scenes.json"

STAC_URL = "https://earth-search.aws.element84.com/v1"
COLLECTION = "sentinel-2-c1-l2a"

START_DATE = "2026-10-01"
END_DATE = date.today().isoformat()

MAX_CLOUD_COVER = 20
MAX_SCENES = 20


# ==========================================
# LOAD KAU KUNTLA AREA OF INTEREST
# ==========================================

print("\nLoading Kaukuntla GIS boundary...")

gdf = gpd.read_file(GIS_FILE)

if gdf.crs is None:
    raise ValueError("GIS file has no CRS.")

aoi = gdf.to_crs(epsg=4326)

# Search the bounding box of the village GIS layer.
minx, miny, maxx, maxy = aoi.total_bounds

bbox = [minx, miny, maxx, maxy]

print("Kaukuntla bounding box:", bbox)


# ==========================================
# CONNECT TO STAC
# ==========================================

print("\nConnecting to Sentinel-2 catalogue...")

catalog = Client.open(STAC_URL)

print("Connected:", STAC_URL)


# ==========================================
# SEARCH SENTINEL-2 L2A
# ==========================================

print("\nSearching Sentinel-2 scenes...")

search = catalog.search(
    collections=[COLLECTION],
    bbox=bbox,
    datetime=f"{START_DATE}/{END_DATE}",
    query={
        "eo:cloud_cover": {
            "lt": MAX_CLOUD_COVER
        }
    },
    max_items=MAX_SCENES
)

items = list(search.items())

if not items:
    raise RuntimeError(
        "No Sentinel-2 scenes found. "
        "Try a wider date range or cloud threshold."
    )

# Sort by lowest cloud cover, then newest acquisition.
items.sort(
    key=lambda item: (
        item.properties.get("eo:cloud_cover", 100),
        item.datetime
    ),
    reverse=False
)

# ==========================================
# EXTRACT SCENE METADATA
# ==========================================

results = []

for item in items:

    cloud = item.properties.get(
        "eo:cloud_cover"
    )

    scene = {
        "scene_id": item.id,
        "datetime": (
            item.datetime.isoformat()
            if item.datetime else None
        ),
        "cloud_cover_percent": cloud,
        "platform": item.properties.get("platform"),
        "collection": item.collection_id,
        "assets": {}
    }

    for key, asset in item.assets.items():

        scene["assets"][key] = {
            "href": asset.href,
            "media_type": asset.media_type,
            "roles": asset.roles
        }

    results.append(scene)


# ==========================================
# SAVE INVENTORY
# ==========================================

with open(OUTPUT_JSON, "w", encoding="utf-8") as f:

    json.dump(
        results,
        f,
        indent=2,
        ensure_ascii=False
    )


# ==========================================
# DISPLAY RESULTS
# ==========================================

print("\n===== SENTINEL-2 SCENE INVENTORY =====")

print("Scenes discovered:", len(results))

for index, scene in enumerate(results, start=1):

    print(f"\nSCENE {index}")
    print("ID:", scene["scene_id"])
    print("Date:", scene["datetime"])
    print("Cloud cover:", scene["cloud_cover_percent"])
    print("Platform:", scene["platform"])

    print("Available assets:")

    for key, asset in scene["assets"].items():
        print(" -", key, "|", asset["media_type"])

print("\nInventory saved:")
print(OUTPUT_JSON)

print("\nSource GIS was not modified.")
