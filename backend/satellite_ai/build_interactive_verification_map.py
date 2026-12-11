import json
import os
import folium
from collections import defaultdict

SOURCE = "outputs/reports/satellite_ai/cropmentis_parcel_verification_map.geojson"
OUTPUT = "outputs/reports/satellite_ai/cropmentis_kaukuntla_interactive_map.html"

COLORS = {
    "HIGH": "#e53935",
    "MEDIUM": "#fb8c00",
    "STANDARD": "#43a047",
    "DATA REVIEW": "#757575",
}

with open(SOURCE, encoding="utf-8") as f:
    geojson = json.load(f)


features = geojson["features"]

# Flatten nested government crop records for parcel popups
for feature in features:
    properties = feature.setdefault("properties", {})
    crop = properties.get("cropmentis_data") or {}

    subdivisions = crop.get("subdivisions") or []

    properties.update({
        "government_dominant_crop": crop.get("dominant_crop", "Not available"),
        "government_season": crop.get("season", "Not available"),
        "government_fin_year": crop.get("fin_year", "Not available"),
        "government_subdivision_count": crop.get("subdivision_count", 0),
        "government_subdivisions_display": ", ".join(map(str, subdivisions)) or "Not available",
        "government_crop_record_count": crop.get("record_count", 0),
        "government_workbook_area_guntas": crop.get("workbook_extent_guntas", "Not available"),
        "government_gis_area_guntas": crop.get("gis_area_guntas", "Not available"),
        "government_area_mismatch": (
            "YES - REVIEW" if crop.get("area_mismatch") is True
            else "NO" if crop.get("area_mismatch") is False
            else "Not available"
        ),
    })

# Group features by verification priority
groups = defaultdict(list)
all_coordinates = []

def collect_coordinates(obj):
    if isinstance(obj, list):
        if len(obj) >= 2 and all(
            isinstance(v, (int, float)) for v in obj[:2]
        ):
            all_coordinates.append(obj[:2])
        else:
            for item in obj:
                collect_coordinates(item)

for feature in features:
    priority = feature.get("properties", {}).get(
        "verification_priority", "DATA REVIEW"
    )
    groups[priority].append(feature)
    collect_coordinates(feature.get("geometry", {}).get("coordinates", []))

if not all_coordinates:
    raise ValueError("No valid coordinates found in GeoJSON")

longitudes = [c[0] for c in all_coordinates]
latitudes = [c[1] for c in all_coordinates]

south, north = min(latitudes), max(latitudes)
west, east = min(longitudes), max(longitudes)

# Create map
m = folium.Map(
    location=[(south + north) / 2, (west + east) / 2],
    zoom_start=14,
    tiles=None,
    control_scale=True
)

# Esri satellite imagery basemap
folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attr="Tiles © Esri — Source: Esri, Maxar, Earthstar Geographics, and others",
    name="Satellite Imagery",
    overlay=False,
    control=True
).add_to(m)


# Add one selectable layer per priority
for priority in ["HIGH", "MEDIUM", "STANDARD", "DATA REVIEW"]:
    selected = groups.get(priority, [])

    if not selected:
        continue

    layer = folium.FeatureGroup(
        name=f"{priority} ({len(selected)} parcels)",
        show=True
    )

    folium.GeoJson(
        {
            "type": "FeatureCollection",
            "features": selected
        },
        name=priority,
        style_function=lambda feature, p=priority: {
            "fillColor": COLORS[p],
            "color": COLORS[p],
            "weight": 1.2,
            "fillOpacity": 0.55
        },
        highlight_function=lambda feature: {
            "weight": 3,
            "fillOpacity": 0.8
        },
        tooltip=folium.GeoJsonTooltip(
            fields=[
                "cropmentis_feature_id",
                "parcel_num",
                "verification_priority"
            ],
            aliases=[
                "Cropmentis ID:",
                "Survey number:",
                "Priority:"
            ],
            sticky=True
        ),
        popup=folium.GeoJsonPopup(
            fields=[
                "cropmentis_feature_id",
                "parcel_num",
                "verification_priority",
                "government_dominant_crop",
                "government_season",
                "government_fin_year",
                "government_subdivision_count",
                "government_subdivisions_display",
                "government_crop_record_count",
                "government_workbook_area_guntas",
                "government_gis_area_guntas",
                "government_area_mismatch",
                "verification_reason",
                "dec_mean_ndvi",
                "feb_mean_ndvi",
                "ndvi_change_feb_minus_dec",
                "field_verification_status",
                "government_crop_record_status",
                "geometry_source",
                "relative_assignment_score"
            ],
            aliases=[
                "Cropmentis ID:",
                "Survey number:",
                "Priority:",
                "Government crop:",
                "Season:",
                "Financial year:",
                "Subdivision count:",
                "Subdivisions:",
                "Crop records:",
                "Workbook area (guntas):",
                "GIS area (guntas):",
                "Area mismatch:",
                "Priority reason:",
                "December NDVI:",
                "February NDVI:",
                "NDVI change:",
                "Field verification:",
                "Government record status:",
                "Geometry source:",
                "Assignment score:"
            ],
            labels=True,
            max_width=350
        )
    ).add_to(layer)

    layer.add_to(m)

# Fit map to all parcel geometries
m.fit_bounds([[south, west], [north, east]])

# Add layer selector
folium.LayerControl(collapsed=False).add_to(m)

# Add map title and legend
legend = """
<div style="
position: fixed;
bottom: 35px;
left: 35px;
z-index: 9999;
background: white;
padding: 12px 16px;
border: 1px solid #aaa;
border-radius: 6px;
font-size: 13px;
color: #222;
">
<b>Cropmentis | Parcel Verification</b><br>
<span style="color:#e53935">●</span> High priority<br>
<span style="color:#fb8c00">●</span> Medium priority<br>
<span style="color:#43a047">●</span> Standard<br>
<span style="color:#757575">●</span> Data review
</div>
"""
m.get_root().html.add_child(folium.Element(legend))

os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
m.save(OUTPUT)

print("CROPMENTIS INTERACTIVE MAP CREATED")
print("Output:", OUTPUT)
print("Folium version:", folium.__version__)
print("Total features:", len(features))
print("Map centre:", (round((south+north)/2, 6), round((west+east)/2, 6)))
print("\nPRIORITY LAYERS")
for priority in ["HIGH", "MEDIUM", "STANDARD", "DATA REVIEW"]:
    print(priority + ":", len(groups.get(priority, [])))
print("\nOpen the HTML file in your browser to inspect the map.")
