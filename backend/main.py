from pathlib import Path
import math
import re
import uuid

import pandas as pd
import geopandas as gpd

from fastapi import (
    FastAPI,
    HTTPException,
    UploadFile,
    File,
    Form,
)
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from backend.verification_store import (
    initialize_database,
    get_case_update,
    save_case_update,
    get_audit_history,
    add_evidence,
    get_evidence,
    create_district_assignment,
    get_district_assignments,
    update_district_assignment,
    reassign_district_assignment,
    save_field_inspection,
    get_field_inspections,
)

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "outputs/reports/officer_action_register/cropmentis_issue_level_verification.xlsx"
GIS_FILE = ROOT / "data/gis_boundaries/Cropmentis_Kaukuntla_Existing_GIS.geojson"
MASTER_REGISTER = ROOT / "outputs/reports/cropmentis_master_register/cropmentis_master_subdivision_register.csv"

app = FastAPI(title="Cropmentis Intelligence API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://cropmentis-intelligence-tasp.netlify.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

initialize_database()

EVIDENCE_DIR = ROOT / "data" / "verification" / "evidence"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EVIDENCE_TYPES = {
    ".jpg", ".jpeg", ".png", ".pdf"
}

MAX_EVIDENCE_SIZE = 10 * 1024 * 1024
VALID_STATUSES = {
    "Pending Review",
    "Under Verification",
    "Verified",
    "Escalated",
}


def validate_exception_case(case_id):
    audit_file = (
        ROOT
        / "outputs/reports/reconciliation_area_validation/"
          "crop_record_quality_audit_corrected.csv"
    )

    if not audit_file.exists():
        raise HTTPException(status_code=404, detail="Audit file not found")

    df = pd.read_csv(audit_file, usecols=["subdivision_key"])
    valid_ids = set(df["subdivision_key"].dropna().astype(str))

    if case_id not in valid_ids:
        raise HTTPException(status_code=404, detail="Exception case not found")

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


SATELLITE_COMPARISON_FILE = (
    ROOT / "outputs/reports/parcel_ndvi_comparison/"
    "kaukuntla_parcel_ndvi_comparison.csv"
)

SATELLITE_QC_FILE = (
    ROOT / "outputs/reports/parcel_ndvi_quality_control/"
    "kaukuntla_ndvi_quality_control.csv"
)


def load_satellite_lookup():
    """Load parcel-level NDVI comparison and quality-control evidence."""
    if not SATELLITE_COMPARISON_FILE.exists() or not SATELLITE_QC_FILE.exists():
        return {}

    comparison = pd.read_csv(
        SATELLITE_COMPARISON_FILE,
        dtype={"parcel_num": "string"}
    )
    quality = pd.read_csv(
        SATELLITE_QC_FILE,
        dtype={"parcel_num": "string"}
    )

    quality_lookup = {
        normalize_key(row.get("parcel_num")): row.to_dict()
        for _, row in quality.iterrows()
        if normalize_key(row.get("parcel_num"))
    }

    lookup = {}

    for _, row in comparison.iterrows():
        key = normalize_key(row.get("parcel_num"))
        if not key:
            continue

        qc = quality_lookup.get(key, {})

        lookup[key] = {
            "available": True,
            "parcel_number": key,
            "dec_mean_ndvi": safe_value(row.get("dec_mean_ndvi")),
            "dec_median_ndvi": safe_value(row.get("dec_median_ndvi")),
            "dec_coverage_pct": safe_value(row.get("dec_valid_coverage_pct")),
            "feb_mean_ndvi": safe_value(row.get("feb_mean_ndvi")),
            "feb_median_ndvi": safe_value(row.get("feb_median_ndvi")),
            "feb_coverage_pct": safe_value(row.get("feb_valid_coverage_pct")),
            "mean_ndvi_change": safe_value(row.get("mean_ndvi_change")),
            "vegetation_signal_status": safe_value(
                row.get("vegetation_signal_status")
            ),
            "interpretation_note": safe_value(row.get("interpretation_note")),
            "quality_control_status": safe_value(
                qc.get("quality_control_status")
            ),
            "dec_coverage_pass": safe_value(qc.get("dec_coverage_pass")),
            "feb_coverage_pass": safe_value(qc.get("feb_coverage_pass")),
            "paired_coverage_pass": safe_value(qc.get("paired_coverage_pass")),
        }

    return lookup


SATELLITE_LOOKUP = load_satellite_lookup()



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

        lookup[parent_key] = {
            "subdivision_records": details,
            "crop_groups": list(crop_totals.values()),
            "subdivision_count": len(details),
            "workbook_record_count": len(group),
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
        satellite_evidence = SATELLITE_LOOKUP.get(
            parent_key,
            {
                "available": False,
                "parcel_number": parent_key,
                "quality_control_status": "No matching satellite record",
            },
        )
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
            "candidate_assignment": bool(subdivision_records),
            "crop_map_color": parent_color,
            "crop_map_status": map_status,
            "evidence_status": (
                "Government workbook records linked to parent GIS reference; "
                "subdivision boundaries not independently mapped"
                if subdivision_records else "No linked subdivision register records"
            ),
            "satellite_evidence": safe_value(satellite_evidence),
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


@app.get("/api/exceptions")
def exception_register():
    """Return subdivision-level crop and area exceptions from the corrected audit."""
    audit_file = (
        ROOT
        / "outputs/reports/reconciliation_area_validation/"
          "crop_record_quality_audit_corrected.csv"
    )

    if not audit_file.exists():
        raise HTTPException(status_code=404, detail="Corrected audit file not found")

    try:
        df = pd.read_csv(audit_file, low_memory=False)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    required = [
        "subdivision_key", "BaseSurveyNo", "SurveyNo",
        "subdivision_crop_status", "crop_area_exceeds_extent",
        "unique_extent_guntas", "crop_sown_guntas_sum_diagnostic",
        "source_row_id", "CropName", "NoCrop", "Season", "FinYear"
    ]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise HTTPException(
            status_code=500,
            detail=f"Audit columns missing: {', '.join(missing)}"
        )

    exceeds = (
        df["crop_area_exceeds_extent"]
        .astype(str).str.strip().str.lower()
        .isin(["true", "1", "yes"])
    )
    review_status = (
        df["subdivision_crop_status"]
        .astype(str)
        .str.contains("conflict|verify", case=False, na=False)
    )

    flagged = df[exceeds | review_status].copy()
    cases = []

    for subdivision, group in flagged.groupby("subdivision_key", dropna=False):
        first = group.iloc[0]
        crop_status = str(first["subdivision_crop_status"])
        source_rows = []

        for _, row in group.iterrows():
            source_rows.append({
                "source_row_id": safe_value(row["source_row_id"]),
                "crop": safe_value(row["CropName"]),
                "no_crop": safe_value(row["NoCrop"]),
                "season": safe_value(row["Season"]),
                "financial_year": safe_value(row["FinYear"]),
            })

        cases.append({
            "case_id": str(subdivision),
            "parent_survey": safe_value(first["BaseSurveyNo"]),
            "subdivision": safe_value(first["SurveyNo"]),
            "season": safe_value(first["Season"]),
            "financial_year": safe_value(first["FinYear"]),
            "issue": crop_status,
            "land_extent_guntas": safe_value(first["unique_extent_guntas"]),
            "crop_sown_guntas_diagnostic": safe_value(
                first["crop_sown_guntas_sum_diagnostic"]
            ),
            "excess_guntas_diagnostic": safe_value(
                float(first["crop_sown_guntas_sum_diagnostic"])
                - float(first["unique_extent_guntas"])
            ),
            "source_row_count": len(group),
            "source_rows": source_rows,
            "status": "Pending Review",
            "officer_remarks": "",
            "evidence_note": "",
            "field_verified": False,
        })

    return {
        "project": "Cropmentis",
        "pilot": "Kaukuntla, Mahabubnagar",
        "source": "Corrected government crop record quality audit",
        "case_count": len(cases),
        "source_row_count": len(flagged),
        "cases": cases,
        "notice": (
            "These are automated review flags, not confirmed errors. "
            "Source records are preserved; no field verification is claimed."
        ),
    }


@app.put("/api/exceptions/{case_id:path}/update")
def update_exception(
    case_id: str,
    status: str = Form(...),
    officer_name: str = Form(...),
    officer_remarks: str = Form(""),
    evidence_note: str = Form(""),
    field_verified: bool = Form(False),
):
    validate_exception_case(case_id)

    if status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid verification status")

    if not officer_name.strip():
        raise HTTPException(status_code=400, detail="Officer name is required")

    if field_verified and status != "Verified":
        raise HTTPException(
            status_code=400,
            detail="Field verification can only be marked true when status is Verified"
        )

    if field_verified:
        inspections = get_field_inspections(case_id)
        confirmed = any(
            bool(item["field_visit_confirmed"])
            for item in inspections
        )
        if not confirmed:
            raise HTTPException(
                status_code=400,
                detail="Record and confirm a field inspection before marking this case verified"
            )

    save_case_update(
        case_id=case_id,
        status=status,
        officer_name=officer_name.strip(),
        officer_remarks=officer_remarks.strip(),
        evidence_note=evidence_note.strip(),
        field_verified=field_verified,
    )

    return {
        "success": True,
        "case_id": case_id,
        "status": status,
        "message": "Officer verification update saved successfully",
    }


@app.post("/api/exceptions/{case_id:path}/inspection")
def record_field_inspection(
    case_id: str,
    officer_name: str = Form(...),
    observed_crop: str = Form(...),
    inspected_area_guntas: float = Form(...),
    inspection_date: str = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    location_accuracy_m: float = Form(None),
    remarks: str = Form(""),
    field_visit_confirmed: bool = Form(False),
):
    validate_exception_case(case_id)

    if not officer_name.strip():
        raise HTTPException(status_code=400, detail="Officer name is required")

    if not observed_crop.strip():
        raise HTTPException(status_code=400, detail="Observed crop is required")

    if inspected_area_guntas < 0:
        raise HTTPException(status_code=400, detail="Inspected area cannot be negative")

    if not -90 <= latitude <= 90:
        raise HTTPException(status_code=400, detail="Invalid GPS latitude")

    if not -180 <= longitude <= 180:
        raise HTTPException(status_code=400, detail="Invalid GPS longitude")

    if location_accuracy_m is not None and location_accuracy_m < 0:
        raise HTTPException(status_code=400, detail="Invalid GPS accuracy")

    parsed_date = pd.to_datetime(inspection_date, errors="coerce")
    if pd.isna(parsed_date):
        raise HTTPException(status_code=400, detail="Invalid inspection date")

    inspection_id = save_field_inspection(
        case_id=case_id,
        officer_name=officer_name.strip(),
        observed_crop=observed_crop.strip(),
        inspected_area_guntas=inspected_area_guntas,
        inspection_date=inspection_date,
        latitude=latitude,
        longitude=longitude,
        location_accuracy_m=location_accuracy_m,
        remarks=remarks.strip(),
        field_visit_confirmed=field_visit_confirmed,
    )

    return {
        "success": True,
        "case_id": case_id,
        "inspection_id": inspection_id,
        "field_visit_confirmed": field_visit_confirmed,
        "message": "Field inspection recorded successfully",
    }


@app.get("/api/exceptions/{case_id:path}/details")
def exception_details(case_id: str):
    validate_exception_case(case_id)

    return {
        "case_id": case_id,
        "update": get_case_update(case_id),
        "evidence": get_evidence(case_id),
        "inspections": get_field_inspections(case_id),
        "audit_history": get_audit_history(case_id),
    }


@app.post("/api/exceptions/{case_id:path}/evidence")
async def upload_exception_evidence(
    case_id: str,
    file: UploadFile = File(...),
    uploaded_by: str = Form("Cropmentis Officer"),
):
    validate_exception_case(case_id)

    if not uploaded_by.strip():
        raise HTTPException(status_code=400, detail="Uploader name is required")

    original_name = Path(file.filename or "").name
    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_EVIDENCE_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, JPEG, PNG and PDF files are allowed",
        )

    content = await file.read(MAX_EVIDENCE_SIZE + 1)

    if not content:
        raise HTTPException(status_code=400, detail="Empty file")

    if len(content) > MAX_EVIDENCE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Maximum evidence file size is 10 MB",
        )

    signatures = {
        ".jpg": content.startswith(b"\xff\xd8\xff"),
        ".jpeg": content.startswith(b"\xff\xd8\xff"),
        ".png": content.startswith(b"\x89PNG\r\n\x1a\n"),
        ".pdf": content.startswith(b"%PDF-"),
    }

    if not signatures.get(extension, False):
        raise HTTPException(
            status_code=400,
            detail="File content does not match its extension",
        )

    stored_name = f"{uuid.uuid4().hex}{extension}"
    destination = EVIDENCE_DIR / stored_name

    try:
        destination.write_bytes(content)

        add_evidence(
            case_id=case_id,
            filename=original_name,
            stored_path=str(destination.relative_to(ROOT)),
            content_type=file.content_type,
            uploaded_by=uploaded_by.strip(),
        )
    except Exception:
        destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500,
            detail="Could not save evidence file",
        )
    finally:
        await file.close()

    return {
        "success": True,
        "case_id": case_id,
        "filename": original_name,
        "message": "Evidence uploaded successfully",
    }


@app.get("/api/exceptions/{case_id:path}/evidence/{evidence_id}/download")
def download_exception_evidence(case_id: str, evidence_id: int):
    validate_exception_case(case_id)

    evidence_items = get_evidence(case_id)
    evidence_item = next(
        (item for item in evidence_items if item["id"] == evidence_id),
        None,
    )

    if evidence_item is None:
        raise HTTPException(status_code=404, detail="Evidence not found")

    file_path = (ROOT / evidence_item["stored_path"]).resolve()

    if not file_path.is_relative_to(EVIDENCE_DIR.resolve()):
        raise HTTPException(status_code=403, detail="Invalid evidence path")

    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Evidence file missing")

    return FileResponse(
        path=file_path,
        filename=evidence_item["filename"],
        media_type=evidence_item["content_type"] or "application/octet-stream",
    )


# DISTRICT ADMINISTRATION — OFFICER ASSIGNMENTS

@app.get("/api/district/assignments")
def list_district_assignments():
    return {
        "success": True,
        "assignments": get_district_assignments()
    }


@app.post("/api/district/assignments")
def assign_district_case(
    case_id: str = Form(...),
    officer_name: str = Form(...),
    designation: str = Form("Field Officer"),
    village: str = Form("Kaukuntla"),
    mandal: str = Form("Devarkadara"),
    assigned_by: str = Form(...)
):
    case_id = case_id.strip()
    officer_name = officer_name.strip()
    assigned_by = assigned_by.strip()

    if not case_id or not officer_name or not assigned_by:
        raise HTTPException(
            status_code=400,
            detail="Case ID, officer name and assigned-by name are required."
        )

    validate_exception_case(case_id)

    assignment_id = create_district_assignment(
        case_id=case_id,
        officer_name=officer_name,
        designation=designation.strip(),
        village=village.strip(),
        mandal=mandal.strip(),
        assigned_by=assigned_by
    )

    return {
        "success": True,
        "assignment_id": assignment_id,
        "case_id": case_id,
        "officer_name": officer_name,
        "message": "District assignment created successfully."
    }



@app.patch("/api/district/assignments/{assignment_id}/status")
def update_assignment_status(
    assignment_id: int,
    status: str = Form(...),
    updated_by: str = Form(...)
):
    try:
        result = update_district_assignment(
            assignment_id, status.strip(), updated_by.strip()
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not result:
        raise HTTPException(status_code=404, detail="Assignment not found")

    return {
        "success": True,
        "assignment": result,
        "message": "Assignment status updated."
    }


@app.post("/api/district/assignments/{assignment_id}/reassign")
def reassign_assignment(
    assignment_id: int,
    officer_name: str = Form(...),
    designation: str = Form("Agriculture Extension Officer"),
    assigned_by: str = Form(...)
):
    if not officer_name.strip() or not assigned_by.strip():
        raise HTTPException(
            status_code=400,
            detail="Officer name and assigned-by name are required."
        )

    try:
        new_id = reassign_district_assignment(
            assignment_id,
            officer_name.strip(),
            designation.strip(),
            assigned_by.strip()
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not new_id:
        raise HTTPException(status_code=404, detail="Assignment not found")

    return {
        "success": True,
        "new_assignment_id": new_id,
        "message": "Officer reassigned. Previous assignment history retained."
    }
