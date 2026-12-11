
import geopandas as gpd
from shapely.geometry import box

aoi = gpd.read_file(
    "data/processed/satellite_assessment/"
    "kaukuntla_parent_satellite_candidates.geojson"
).to_crs("EPSG:32643")

tiles = {
    "T43QGU": box(699960, 1790220, 809760, 1900020),
    "T43QHU": box(799980, 1790220, 909780, 1900020)
}

print("AOI bounds:", aoi.total_bounds)
print("AOI total area (hectares):", round(aoi.geometry.area.sum() / 10000, 2))

for name, tile in tiles.items():
    covered_area = aoi.geometry.intersection(tile).area.sum()
    total_area = aoi.geometry.area.sum()

    print(f"\n{name}")
    print("Covered area (hectares):", round(covered_area / 10000, 2))
    print("AOI coverage (%):", round(covered_area / total_area * 100, 2))
