
from pathlib import Path
import geopandas as gpd
import pandas as pd
import folium
from folium.features import GeoJsonTooltip

# ==================================================
# CROPMENTIS — PRIORITY PARCEL SPATIAL INSPECTION
# Target: TG-KOUK-0323
# ==================================================

ROOT = Path(__file__).resolve().parents[2]

GIS_FILE = (
    ROOT / "data" / "gis_boundaries"
    / "Cropmentis_Kaukuntla_Existing_GIS.geojson"
)

REGISTER_FILE = (
    ROOT / "outputs" / "reports"
    / "parcel_identity_register.xlsx"
)

OUTPUT_DIR = ROOT / "outputs" / "maps"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = (
    OUTPUT_DIR / "kaukuntla_TG-KOUK-0323_investigation.html"
)

TARGET_FEATURE = "TG-KOUK-0323"

# ==================================================
# LOAD DATA
# ==================================================

print("Loading GIS and investigation register...")

gdf = gpd.read_file(GIS_FILE)
register = pd.read_excel(
    REGISTER_FILE,
    sheet_name="Investigation_Register"
)

if gdf.crs is None:
    raise ValueError("GIS file has no defined CRS.")

required_gis = [
    "cropmentis_feature_id",
    "parcel_num"
]

for col in required_gis:
    if col not in gdf.columns:
        raise ValueError(f"Missing GIS column: {col}")

target_record = register[
    register["Feature_ID"].astype(str) == TARGET_FEATURE
]

if target_record.empty:
    raise ValueError(
        f"{TARGET_FEATURE} not found in investigation register."
    )

target_record = target_record.iloc[0]

NEAREST_FEATURE = str(
    target_record["Nearest_Feature_ID"]
)

NEAREST_PARCEL = str(
    target_record["Nearest_Identified_Parcel"]
)

# Work in metric CRS for distance and map extent.
metric = gdf.to_crs(epsg=32643).copy()

metric["feature_id"] = (
    metric["cropmentis_feature_id"].astype(str)
)

metric["parcel_id"] = (
    metric["parcel_num"]
    .fillna("")
    .astype(str)
    .replace("nan", "")
)

metric["area_acres"] = (
    metric.geometry.area / 4046.8564224
)

# ==================================================
# FIND TARGET AND NEAREST FEATURES
# ==================================================

target = metric[
    metric["feature_id"] == TARGET_FEATURE
]

nearest = metric[
    metric["feature_id"] == NEAREST_FEATURE
]

if len(target) != 1:
    raise ValueError(
        f"Expected one target feature; found {len(target)}."
    )

if len(nearest) != 1:
    raise ValueError(
        f"Expected one nearest feature; found {len(nearest)}."
    )

target_row = target.iloc[0]
nearest_row = nearest.iloc[0]

target_centroid = target_row.geometry.centroid
nearest_centroid = nearest_row.geometry.centroid

actual_distance = target_centroid.distance(
    nearest_centroid
)

# ==================================================
# PREPARE MAP DATA
# ==================================================

# Add investigation status to each GIS feature.
status_lookup = (
    register.set_index("Feature_ID")["Identifier_Status"]
    .to_dict()
)

metric["investigation_status"] = (
    metric["feature_id"]
    .map(status_lookup)
    .fillna("IDENTIFIED")
)

# Convert to WGS84 for web mapping.
web_gdf = metric.to_crs(epsg=4326)

# Map centre between target and nearest parcel.
target_web = gpd.GeoSeries(
    [target_centroid],
    crs="EPSG:32643"
).to_crs(epsg=4326).iloc[0]

nearest_web = gpd.GeoSeries(
    [nearest_centroid],
    crs="EPSG:32643"
).to_crs(epsg=4326).iloc[0]

center_lat = (
    target_web.y + nearest_web.y
) / 2

center_lon = (
    target_web.x + nearest_web.x
) / 2

# ==================================================
# CREATE MAP
# ==================================================

m = folium.Map(
    location=[center_lat, center_lon],
    zoom_start=16,
    tiles=None,
    control_scale=True
)

# Satellite imagery background
folium.TileLayer(
    tiles=(
        "https://server.arcgisonline.com/ArcGIS/rest/services/"
        "World_Imagery/MapServer/tile/{z}/{y}/{x}"
    ),
    attr="Esri, Maxar, Earthstar Geographics and GIS User Community",
    name="Satellite Imagery",
    overlay=False,
    control=True
).add_to(m)

# Optional road and place labels
folium.TileLayer(
    "CartoDB positron",
    name="Street Map",
    overlay=False,
    control=True
).add_to(m)

# ==================================================
# ALL 850 GIS FEATURES
# ==================================================

def parcel_style(feature):

    props = feature["properties"]

    feature_id = str(
        props.get("feature_id", "")
    )

    status = props.get(
        "investigation_status",
        "IDENTIFIED"
    )

    if feature_id == TARGET_FEATURE:
        return {
            "fillColor": "#ef4444",
            "color": "#991b1b",
            "weight": 4,
            "fillOpacity": 0.75
        }

    if feature_id == NEAREST_FEATURE:
        return {
            "fillColor": "#2563eb",
            "color": "#1e40af",
            "weight": 4,
            "fillOpacity": 0.75
        }

    if status == "MISSING":
        return {
            "fillColor": "#f59e0b",
            "color": "#92400e",
            "weight": 2,
            "fillOpacity": 0.55
        }

    if status == "DUPLICATE":
        return {
            "fillColor": "#a855f7",
            "color": "#6b21a8",
            "weight": 2,
            "fillOpacity": 0.6
        }

    return {
        "fillColor": "#94a3b8",
        "color": "#475569",
        "weight": 1,
        "fillOpacity": 0.18
    }


all_features = folium.FeatureGroup(
    name="All 850 GIS features",
    show=True
)

folium.GeoJson(
    web_gdf[
        [
            "feature_id",
            "parcel_id",
            "area_acres",
            "investigation_status",
            "geometry"
        ]
    ].to_json(),

    name="GIS cadastral features",

    style_function=parcel_style,

    tooltip=GeoJsonTooltip(
        fields=[
            "feature_id",
            "parcel_id",
            "area_acres",
            "investigation_status"
        ],
        aliases=[
            "Feature ID:",
            "Parcel ID:",
            "Area (acres):",
            "Investigation status:"
        ],
        localize=True,
        sticky=True
    )
).add_to(all_features)

all_features.add_to(m)

# ==================================================
# TARGET FEATURE OVERLAY
# ==================================================

target_layer = folium.FeatureGroup(
    name="Priority: TG-KOUK-0323",
    show=True
)

target_web_gdf = web_gdf[
    web_gdf["feature_id"] == TARGET_FEATURE
]

folium.GeoJson(
    target_web_gdf.to_json(),
    style_function=lambda feature: {
        "fillColor": "#ef4444",
        "color": "#7f1d1d",
        "weight": 5,
        "fillOpacity": 0.65
    },
    tooltip=(
        f"TARGET: {TARGET_FEATURE} | "
        f"Missing identifier | "
        f"{target_row['area_acres']:.2f} acres"
    )
).add_to(target_layer)

target_layer.add_to(m)

# ==================================================
# NEAREST IDENTIFIED PARCEL OVERLAY
# ==================================================

nearest_layer = folium.FeatureGroup(
    name=f"Nearest identified parcel: {NEAREST_PARCEL}",
    show=True
)

nearest_web_gdf = web_gdf[
    web_gdf["feature_id"] == NEAREST_FEATURE
]

folium.GeoJson(
    nearest_web_gdf.to_json(),
    style_function=lambda feature: {
        "fillColor": "#2563eb",
        "color": "#1e3a8a",
        "weight": 5,
        "fillOpacity": 0.65
    },
    tooltip=(
        f"Nearest identified parcel: {NEAREST_PARCEL} | "
        f"Feature: {NEAREST_FEATURE} | "
        f"{nearest_row['area_acres']:.2f} acres"
    )
).add_to(nearest_layer)

nearest_layer.add_to(m)

# ==================================================
# CENTROID MARKERS AND DISTANCE LINE
# ==================================================

folium.Marker(
    location=[target_web.y, target_web.x],
    tooltip=f"Target: {TARGET_FEATURE}",
    popup=(
        f"<b>{TARGET_FEATURE}</b><br>"
        f"Missing parcel identifier<br>"
        f"Area: {target_row['area_acres']:.2f} acres"
    ),
    icon=folium.Icon(
        color="red",
        icon="warning-sign"
    )
).add_to(m)

folium.Marker(
    location=[nearest_web.y, nearest_web.x],
    tooltip=f"Nearest parcel: {NEAREST_PARCEL}",
    popup=(
        f"<b>{NEAREST_PARCEL}</b><br>"
        f"Feature: {NEAREST_FEATURE}<br>"
        f"Area: {nearest_row['area_acres']:.2f} acres"
    ),
    icon=folium.Icon(
        color="blue",
        icon="info-sign"
    )
).add_to(m)

folium.PolyLine(
    locations=[
        [target_web.y, target_web.x],
        [nearest_web.y, nearest_web.x]
    ],
    color="black",
    weight=3,
    dash_array="8, 8",
    tooltip=(
        f"Centroid distance: {actual_distance:.2f} metres"
    )
).add_to(m)

# ==================================================
# MAP INFORMATION PANEL
# ==================================================

info_html = f"""
<div style="
position: fixed;
bottom: 25px;
left: 25px;
z-index: 9999;
background: white;
padding: 14px;
border: 1px solid #777;
border-radius: 8px;
font-size: 13px;
box-shadow: 0 2px 8px rgba(0,0,0,0.2);
">
<b>Cropmentis | Parcel Investigation</b><br>
<span style="color:#dc2626;">●</span>
Target: {TARGET_FEATURE}<br>
<span style="color:#2563eb;">●</span>
Nearest identified parcel: {NEAREST_PARCEL}<br>
<span style="color:#f59e0b;">●</span>
Other missing-ID features<br>
<span style="color:#a855f7;">●</span>
Duplicate-ID features<br>
<span style="color:#64748b;">●</span>
Other identified GIS features<br>
<hr>
Target area: {target_row['area_acres']:.2f} acres<br>
Nearest centroid distance: {actual_distance:.2f} m<br>
Status: Pending manual verification
</div>
"""

m.get_root().html.add_child(
    folium.Element(info_html)
)


# ==================================================
# ZOOM TO TARGET NEIGHBOURHOOD
# ==================================================

from shapely.ops import unary_union

# Combine the two actual Shapely geometries.
context = unary_union([
    target.geometry.iloc[0],
    nearest.geometry.iloc[0]
])

# Add a 600-metre viewing margin.
context = context.buffer(600)

# Convert the resulting geometry to WGS84.
context_web = gpd.GeoSeries(
    [context],
    crs="EPSG:32643"
).to_crs(epsg=4326)

minx, miny, maxx, maxy = context_web.total_bounds

m.fit_bounds([
    [miny, minx],
    [maxy, maxx]
])

# ==================================================
# LAYER CONTROL
# ==================================================

folium.LayerControl(
    collapsed=False
).add_to(m)

# ==================================================
# SAVE MAP
# ==================================================

m.save(str(OUTPUT_FILE))

print("\n===== PRIORITY PARCEL MAP =====")
print(f"Target feature: {TARGET_FEATURE}")
print(f"Target area: {target_row['area_acres']:.4f} acres")
print(f"Nearest feature: {NEAREST_FEATURE}")
print(f"Nearest parcel ID: {NEAREST_PARCEL}")
print(f"Centroid distance: {actual_distance:.2f} metres")
print(f"Map saved: {OUTPUT_FILE}")
print("\nOriginal GIS and workbook were not modified.")

