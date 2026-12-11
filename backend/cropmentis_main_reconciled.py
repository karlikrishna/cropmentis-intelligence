from pathlib import Path
import math
import re

import pandas as pd
import geopandas as gpd
from fastapi import FastAPI, HTTPException

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "outputs/reports/officer_action_register/cropmentis_issue_level_verification.xlsx"
GIS_FILE = ROOT / "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
MASTER_REGISTER = ROOT / "outputs/reports/cropmentis_master_register/cropmentis_master_subdivision_register.csv"

app = FastAPI(title="Cropmentis Intelligence API")

try:
    records = pd.read_excel(WORKBOOK, sheet_name="Master Action Register")
    parcels = gpd.read_file(GIS_FILE)
    data_error = None
except Exception as exc:
    records = None
    parcels = None
    data_error = str(exc)

try:
    master_register = pd.read_csv(
        MASTER_REGISTER,
        dtype={"BaseSurveyNo": "string", "SurveyNo": "string",
               "parent_survey_key": "string", "subdivision_key": "string"},
        low_memory=False
    )
    master_register_error = None
except Exception as exc:
    master_register = None
    master_register_error = str(exc)


def safe_value(value):
    if isinstance(value, dict):
        return {str(k): safe_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_value(v) for v in value]
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def normalize_key(value):
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    key = str(value).strip()
    if not key or key.lower() in {"nan", "none", "<na>"}:
        return ""
    return re.sub(r"\s+", "", re.sub(r"\.0$", "", key))


def is_truthy(value):
    if value is None:
        return False
    try:
        if pd.isna(value):
            return False
    except (TypeError, ValueError):
        pass
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value).strip().lower() in {"1", "true", "yes", "y", "no crop", "nocrop"}


def first_nonempty(row, fields):
    for field in fields:
        if field not in row.index:
            continue
        value = row.get(field)
        try:
            if pd.isna(value):
                continue
        except (TypeError, ValueError):
            pass
        value_text = str(value).strip()
        if value_text and value_text.lower() not in {"nan", "none", "<na>"}:
            return value
    return None


CROP_COLORS = {
    "paddy": "#22C55E",
    "maize": "#F59E0B",
    "blackgram": "#A78BFA",
    "mango": "#84CC16",
    "jowar": "#E879F9",
    "pomegranate": "#F43F5E",
    "pomegrante": "#F43F5E",
    "custard apple": "#A3E635",
    "groundnut": "#D97706",
    "sweet orange": "#FB923C",
    "unknown / unverified": "#94A3B8",
    "no crop recorded": "#64748B",
}


def crop_color(name):
    if not name:
        return "#64748B"
    key = str(name).strip().lower()
    if key in CROP_COLORS:
        return CROP_COLORS[key]
    palette = ["#38BDF8", "#F472B6", "#C084FC", "#2DD4BF",
               "#FBBF24", "#818CF8", "#FB7185", "#A3E635"]
    return palette[sum(ord(ch) for ch in key) % len(palette)]



def parse_area_guntas(acres_value, guntas_value):
    """Convert a row's acres/guntas pair to total guntas; return None if absent/invalid."""
    def number(value):
        if value is None:
            return None
        try:
            if pd.isna(value):
                return None
        except (TypeError, ValueError):
            pass
        text = str(value).strip()
        if not text:
            return None
        try:
            result = float(text)
        except (TypeError, ValueError):
            return None
        return result if math.isfinite(result) else None

    acres = number(acres_value)
    guntas = number(guntas_value)
    if acres is None and guntas is None:
        return None
    return (acres or 0) * 40 + (guntas or 0)


def format_area_guntas(total_guntas):
    if total_guntas is None:
        return None
    total_guntas = round(float(total_guntas), 2)
    acres = math.floor(total_guntas / 40)
    guntas = round(total_guntas - acres * 40, 2)
    if guntas.is_integer():
        guntas = int(guntas)
    return {
        "acres": acres,
        "guntas": guntas,
        "total_guntas": total_guntas,
        "display": f"{acres} acres {guntas} guntas",
    }


def reconcile_parent_areas(group):
    """
    Survey area is counted once per unique subdivision reference.
    Repeated rows with the same area are deduplicated. If a subdivision has
    conflicting survey-area values, it is excluded from the total and flagged.
    Crop-sown area remains a sum of source crop rows and is flagged if it exceeds
    the unique-subdivision survey area.
    """
    subdivision_col = "subdivision_key" if "subdivision_key" in group.columns else "SurveyNo"
    survey_parts = {}
    duplicate_rows = 0

    for _, row in group.iterrows():
        subdivision = normalize_key(row.get(subdivision_col))
        if not subdivision:
            continue
        area = parse_area_guntas(row.get("Survey_Acres"), row.get("Survey_Guntas"))
        if area is None:
            continue
        survey_parts.setdefault(subdivision, []).append(round(area, 4))

    survey_total = 0.0
    conflicting = []
    included = 0
    for subdivision, values in survey_parts.items():
        distinct_values = sorted(set(values))
        if len(distinct_values) > 1:
            conflicting.append(subdivision)
            continue
        survey_total += distinct_values[0]
        included += 1
        duplicate_rows += max(0, len(values) - 1)

    crop_sown_total = 0.0
    crop_sown_rows = 0
    for _, row in group.iterrows():
        area = parse_area_guntas(row.get("CropSown_Acres"), row.get("CropSown_Guntas"))
        if area is not None:
            crop_sown_total += area
            crop_sown_rows += 1

    survey_area = format_area_guntas(survey_total) if included else None
    crop_sown_area = format_area_guntas(crop_sown_total) if crop_sown_rows else None
    exceeds = bool(
        survey_area is not None and crop_sown_area is not None
        and crop_sown_area["total_guntas"] > survey_area["total_guntas"]
    )

    if conflicting:
        status = "Review required: conflicting survey-area values for one or more subdivisions"
    elif exceeds:
        status = "Review required: summed crop-sown entries exceed unique survey area"
    elif duplicate_rows:
        status = "Deduplicated repeated subdivision survey-area entries"
    else:
        status = "Area records reconciled"

    return {
        "survey_area": survey_area,
        "crop_sown_area": crop_sown_area,
        "unique_subdivision_count": int(group[subdivision_col].map(normalize_key).replace("", pd.NA).nunique()),
        "survey_area_subdivisions_included": included,
        "duplicate_survey_area_rows_deduplicated": duplicate_rows,
        "conflicting_survey_area_subdivisions": conflicting,
        "crop_sown_source_rows_summed": crop_sown_rows,
        "crop_sown_exceeds_survey_area": exceeds,
        "status": status,
        "method": "Survey area counted once per unique subdivision; crop-sown area summed from individual source crop rows.",
    }


def build_subdivision_lookup():
    """Build parent-to-child details from individual master CSV rows only."""
    lookup = {}
    if master_register is None or master_register.empty:
        return lookup

    df = master_register.copy()
    parent_col = (
        "parent_survey_key" if "parent_survey_key" in df.columns
        else "BaseSurveyNo" if "BaseSurveyNo" in df.columns
        else None
    )
    if parent_col is None:
        return lookup

    df["_parent_key"] = df[parent_col].map(normalize_key)
    df = df[df["_parent_key"] != ""]

    for parent_key, group in df.groupby("_parent_key", sort=False):
        details = []
        crop_totals = {}

        for _, row in group.iterrows():
            subdivision = first_nonempty(row, ["SurveyNo", "subdivision_key"])
            crop_value = first_nonempty(row, ["CropName", "Current_Standing_Crop"])
            no_crop = is_truthy(row.get("NoCrop"))
            status_value = first_nonempty(row, ["crop_record_status"])

            if no_crop:
                crop_name = "No crop recorded"
                status = "Explicit NoCrop recorded"
            elif crop_value is not None:
                crop_name = str(crop_value).strip()
                status = str(status_value or "Crop recorded")
            else:
                crop_name = "Unknown / unverified"
                status = str(status_value or "Crop identity missing")

            color = crop_color(crop_name)
            details.append({
                "sub_survey_number": safe_value(subdivision),
                "parent_survey_number": safe_value(parent_key),
                "recorded_crop": crop_name,
                "candidate_crop": crop_name,
                "crop_type": safe_value(row.get("CropType")),
                "crop_variety": safe_value(row.get("CropVarietyName")),
                "survey_extent": safe_value(row.get("SurveyExtent")),
                "survey_acres": safe_value(row.get("Survey_Acres")),
                "survey_guntas": safe_value(row.get("Survey_Guntas")),
                "crop_sown_acres": safe_value(row.get("CropSown_Acres")),
                "crop_sown_guntas": safe_value(row.get("CropSown_Guntas")),
                "season": safe_value(row.get("Season")),
                "financial_year": safe_value(row.get("FinYear")),
                "crop_record_status": safe_value(status),
                "crop_color": color,
                "allocation_status": (
                    "Government workbook record; subdivision GIS boundary "
                    "not independently available"
                ),
            })

            if crop_name not in crop_totals:
                crop_totals[crop_name] = {
                    "crop": crop_name, "color": color,
                    "workbook_rows": 0, "subdivision_count": 0
                }
            crop_totals[crop_name]["workbook_rows"] += 1
            if subdivision is not None:
                crop_totals[crop_name]["subdivision_count"] += 1

        subdivision_col = "subdivision_key" if "subdivision_key" in group.columns else "SurveyNo"
        unique_subdivision_count = int(
            group[subdivision_col].map(normalize_key).replace("", pd.NA).nunique()
        )
        lookup[parent_key] = {
            "subdivision_records": details,
            "crop_groups": list(crop_totals.values()),
            "subdivision_count": unique_subdivision_count,
            "workbook_record_count": len(group),
            "area_reconciliation": reconcile_parent_areas(group),
        }
    return lookup


SUBDIVISION_LOOKUP = build_subdivision_lookup()


@app.get("/")
def root():
    return {"application": "Cropmentis Intelligence", "status": "online"}


@app.get("/api/health")
def health():
    return {
        "status": "healthy" if data_error is None else "degraded",
        "data_loaded": data_error is None,
        "error": data_error,
        "master_register_loaded": master_register is not None,
        "master_register_error": master_register_error,
        "master_register_rows": 0 if master_register is None else len(master_register),
    }


@app.get("/api/overview")
def overview():
    if data_error:
        raise HTTPException(status_code=503, detail=data_error)
    return {
        "project": "Cropmentis",
        "prototype": "Koukuntla",
        "government_records": len(records),
        "gis_features": len(parcels),
        "crop_missing_rows": int(records["crop_data_missing"].fillna(False).sum()),
        "satellite_pending_rows": int(records["satellite_pending"].fillna(False).sum()),
        "boundary_pending_rows": int(records["subdivision_boundary_pending"].fillna(False).sum()),
    }


@app.get("/api/crops")
def crop_distribution():
    if data_error:
        raise HTTPException(status_code=503, detail=data_error)
    subset = records[records["crop_data_recorded"].fillna(False).astype(bool)].copy()
    subset["CropName"] = subset["CropName"].fillna("").astype(str).str.strip()
    subset = subset[subset["CropName"] != ""]
    counts = subset.groupby("CropName").size().sort_values(ascending=False)
    return {
        "source": "Government workbook",
        "basis": "Rows with recorded crop identity",
        "crops": [{"crop": str(name), "workbook_rows": int(count)}
                  for name, count in counts.items()],
    }


@app.get("/api/verification")
def verification():
    if data_error:
        raise HTTPException(status_code=503, detail=data_error)
    issues = [
        ("Missing crop identity", "crop_data_missing"),
        ("Unmatched GIS parent", "gis_unmatched"),
        ("Duplicate GIS review", "gis_duplicate_review"),
        ("Satellite assessment pending", "satellite_pending"),
        ("Subdivision boundary pending", "subdivision_boundary_pending"),
    ]
    results = []
    for label, column in issues:
        mask = records[column].fillna(False).astype(bool)
        results.append({
            "issue": label,
            "affected_rows": int(mask.sum()),
            "affected_parents": int(records.loc[mask, "parent_survey_key"].nunique()),
        })
    return {"method": "Independent issue flags", "issues": results}


@app.get("/api/parcels")
def parcel_map():
    if data_error:
        raise HTTPException(status_code=503, detail=data_error)

    features = []
    for _, row in parcels.iterrows():
        geometry = row.geometry
        if geometry is None or geometry.is_empty:
            continue

        parent_number = row.get("parcel_num")
        parent_key = normalize_key(parent_number)
        detail = SUBDIVISION_LOOKUP.get(parent_key, {})
        subdivision_records = detail.get("subdivision_records", [])
        crop_groups = detail.get("crop_groups", [])
        crop_names = [item["crop"] for item in crop_groups if item.get("crop")]

        if len(crop_names) == 1:
            parent_color = crop_color(crop_names[0])
            map_status = "One recorded crop across linked workbook rows"
        elif len(crop_names) > 1:
            parent_color = "#38BDF8"
            map_status = "Multiple recorded crops - parent review"
        elif subdivision_records:
            parent_color = "#64748B"
            map_status = "Subdivision records require crop review"
        else:
            parent_color = "#64748B"
            map_status = "No linked subdivision register records"

        crop_summary = [
            {"name": item["crop"], "records": item["workbook_rows"],
             "subdivision_count": item["subdivision_count"]}
            for item in crop_groups
        ]

        properties = {
            "feature_id": safe_value(row.get("cropmentis_feature_id")),
            "parcel_number": safe_value(parent_number),
            "village": safe_value(row.get("village")),
            "mandal": safe_value(row.get("mandal")),
            "district": safe_value(row.get("district")),
            "candidate_dominant_crop": crop_names[0] if len(crop_names) == 1 else None,
            "candidate_crop_summary": safe_value(crop_summary),
            "crop_groups": safe_value(crop_groups),
            "subdivision_records": safe_value(subdivision_records),
            "subdivision_count": detail.get("subdivision_count", 0),
            "workbook_record_count": detail.get("workbook_record_count", 0),
            "area_reconciliation": safe_value(detail.get("area_reconciliation", {})),
            "candidate_assignment": bool(subdivision_records),
            "crop_map_color": parent_color,
            "crop_map_status": map_status,
            "evidence_status": (
                "Government workbook records linked to parent GIS reference; "
                "subdivision boundaries not independently mapped"
                if subdivision_records else "No linked subdivision register records"
            ),
        }

        features.append({
            "type": "Feature",
            "geometry": safe_value(geometry.__geo_interface__),
            "properties": properties,
        })

    return {
        "type": "FeatureCollection",
        "name": "Cropmentis Kaukuntla cadastral layer",
        "metadata": {
            "feature_count": len(features),
            "coordinate_system": str(parcels.crs),
            "master_register_loaded": master_register is not None,
            "master_register_rows": 0 if master_register is None else len(master_register),
            "warning": (
                "Subdivision crop and area attributes come from individual "
                "government workbook rows. The displayed GIS geometry is the "
                "parent cadastral reference only; it does not represent "
                "verified legal subdivision boundaries. Crop records are "
                "not independently verified crop truth."
            ),
        },
        "features": features,
    }
