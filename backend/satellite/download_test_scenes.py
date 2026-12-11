
from pystac_client import Client

client = Client.open("https://stac.dataspace.copernicus.eu/v1/")

scenes = [
    "S2B_MSIL2A_20251213T051119_N0511_R019_T43QGU_20251213T071206",
    "S2A_MSIL2A_20251213T052241_N0511_R062_T43QHU_20251213T083109",
    "S2B_MSIL2A_20260204T051919_N0512_R062_T43QGU_20260204T090926",
    "S2B_MSIL2A_20260204T051919_N0512_R062_T43QHU_20260204T090926",
]

for scene_id in scenes:
    try:
        search = client.search(
            collections=["sentinel-2-l2a"],
            ids=[scene_id]
        )
        items = list(search.items())

        if not items:
            print("Not found:", scene_id)
            continue

        item = items[0]
        print("\nSCENE:", item.id)

        for key in ["B04_10m", "B08_10m", "SCL_20m"]:
            asset = item.assets.get(key)
            if asset:
                print(key, "AVAILABLE")
                print("URL:", asset.href)
            else:
                print(key, "MISSING")

    except Exception as error:
        print("ERROR:", scene_id, error)
