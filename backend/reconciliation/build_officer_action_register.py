
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]

SOURCE = (
    ROOT
    / "outputs/reports/field_verification/"
    / "cropmentis_independent_issue_flags.csv"
)

OUT_DIR = ROOT / "outputs/reports/officer_action_register"
OUT_FILE = OUT_DIR / "cropmentis_issue_level_verification.xlsx"

OUT_DIR.mkdir(parents=True, exist_ok=True)

if not SOURCE.exists():
    raise FileNotFoundError(f"Source CSV not found: {SOURCE}")

df = pd.read_csv(
    SOURCE,
    dtype={
        "BaseSurveyNo": str,
        "SurveyNo": str,
        "parent_survey_key": str,
        "subdivision_key": str,
    }
)

required_columns = [
    "source_row_id",
    "parent_survey_key",
    "subdivision_key",
    "crop_data_missing",
    "gis_unmatched",
    "gis_duplicate_review",
    "satellite_pending",
    "subdivision_boundary_pending",
]

missing = [c for c in required_columns if c not in df.columns]
if missing:
    raise ValueError(f"Missing required source columns: {missing}")


# ---------------------------------------------------------
# 1. Create stable action identifiers
# ---------------------------------------------------------

df["Action_ID"] = [
    f"KM-{int(value):05d}"
    for value in df["source_row_id"]
]


# ---------------------------------------------------------
# 2. Define independent issue workflows
# ---------------------------------------------------------

workflows = {
    "Crop": {
        "flag": "crop_data_missing",
        "prefix": "Crop",
    },
    "GIS": {
        "flag": None,
        "prefix": "GIS",
    },
    "Satellite": {
        "flag": "satellite_pending",
        "prefix": "Satellite",
    },
    "Boundary": {
        "flag": "subdivision_boundary_pending",
        "prefix": "Boundary",
    },
}

# GIS is an issue if either unmatched or duplicate review is required.
df["gis_issue_required"] = (
    df["gis_unmatched"].fillna(False).astype(bool)
    | df["gis_duplicate_review"].fillna(False).astype(bool)
)

workflows["GIS"]["flag"] = "gis_issue_required"

status_values = [
    "Not Required",
    "Pending",
    "Assigned",
    "Field Verified",
    "Approved",
    "Closed",
    "On Hold",
]

for name, config in workflows.items():
    prefix = config["prefix"]
    flag = config["flag"]

    required = df[flag].fillna(False).astype(bool)

    # Each issue gets its own independent status and audit fields.
    df[f"{prefix}_Status"] = required.map(
        {True: "Pending", False: "Not Required"}
    )
    df[f"{prefix}_Assigned_Officer"] = ""
    df[f"{prefix}_Officer_Level"] = ""
    df[f"{prefix}_Assigned_Date"] = ""
    df[f"{prefix}_Verification_Date"] = ""
    df[f"{prefix}_Verification_Outcome"] = ""
    df[f"{prefix}_Remarks"] = ""
    df[f"{prefix}_Reviewed_By"] = ""
    df[f"{prefix}_Approval_Date"] = ""
    df[f"{prefix}_Closure_Date"] = ""


# ---------------------------------------------------------
# 3. Add a general priority indicator
# ---------------------------------------------------------

def determine_priority(row):
    if (
        row["crop_data_missing"]
        or row["gis_unmatched"]
        or row["gis_duplicate_review"]
    ):
        return "High"

    if (
        row["satellite_pending"]
        or row["subdivision_boundary_pending"]
    ):
        return "Medium"

    return "Low"


df["Action_Priority"] = df.apply(determine_priority, axis=1)


# ---------------------------------------------------------
# 4. Build independent issue queues
# ---------------------------------------------------------

crop_queue = df[df["crop_data_missing"].fillna(False)].copy()

gis_queue = df[
    df["gis_issue_required"]
].copy()

satellite_queue = df[
    df["satellite_pending"].fillna(False)
].copy()

boundary_queue = df[
    df["subdivision_boundary_pending"].fillna(False)
].copy()


# ---------------------------------------------------------
# 5. Build parent-level oversight register
# ---------------------------------------------------------

parent_queue = (
    df.groupby(
        ["District", "Mandal", "Village", "parent_survey_key"],
        dropna=False
    )
    .agg(
        Workbook_Rows=("source_row_id", "count"),
        Subdivision_Count=("SurveyNo", "nunique"),
        Missing_Crop_Rows=("crop_data_missing", "sum"),
        Unmatched_GIS_Rows=("gis_unmatched", "sum"),
        Duplicate_GIS_Rows=("gis_duplicate_review", "sum"),
        Satellite_Pending_Rows=("satellite_pending", "sum"),
        Boundary_Pending_Rows=("subdivision_boundary_pending", "sum"),
        GIS_Status=("gis_reconciliation_status", "first"),
        Satellite_Status=("satellite_link_status", "first"),
    )
    .reset_index()
)

parent_queue["Crop_Issue_Open"] = (
    parent_queue["Missing_Crop_Rows"] > 0
)
parent_queue["GIS_Issue_Open"] = (
    (parent_queue["Unmatched_GIS_Rows"] > 0)
    | (parent_queue["Duplicate_GIS_Rows"] > 0)
)
parent_queue["Satellite_Issue_Open"] = (
    parent_queue["Satellite_Pending_Rows"] > 0
)
parent_queue["Boundary_Issue_Open"] = (
    parent_queue["Boundary_Pending_Rows"] > 0
)

parent_queue["Open_Issue_Types"] = (
    parent_queue[
        [
            "Crop_Issue_Open",
            "GIS_Issue_Open",
            "Satellite_Issue_Open",
            "Boundary_Issue_Open",
        ]
    ].sum(axis=1)
)


# ---------------------------------------------------------
# 6. Add concise issue summary
# ---------------------------------------------------------

issue_summary = pd.DataFrame([
    {
        "Issue": "Missing crop identity",
        "Affected workbook rows": int(
            df["crop_data_missing"].sum()
        ),
        "Affected parents": int(
            parent_queue["Crop_Issue_Open"].sum()
        ),
    },
    {
        "Issue": "GIS reconciliation",
        "Affected workbook rows": int(
            df["gis_issue_required"].sum()
        ),
        "Affected parents": int(
            parent_queue["GIS_Issue_Open"].sum()
        ),
    },
    {
        "Issue": "Satellite assessment pending",
        "Affected workbook rows": int(
            df["satellite_pending"].sum()
        ),
        "Affected parents": int(
            parent_queue["Satellite_Issue_Open"].sum()
        ),
    },
    {
        "Issue": "Subdivision boundary verification",
        "Affected workbook rows": int(
            df["subdivision_boundary_pending"].sum()
        ),
        "Affected parents": int(
            parent_queue["Boundary_Issue_Open"].sum()
        ),
    },
])


# ---------------------------------------------------------
# 7. Export workbook
# ---------------------------------------------------------

with pd.ExcelWriter(OUT_FILE, engine="openpyxl") as writer:
    issue_summary.to_excel(
        writer, sheet_name="Issue Summary", index=False
    )

    df.to_excel(
        writer, sheet_name="Master Action Register", index=False
    )

    crop_queue.to_excel(
        writer, sheet_name="Crop Verification", index=False
    )

    gis_queue.to_excel(
        writer, sheet_name="GIS Reconciliation", index=False
    )

    satellite_queue.to_excel(
        writer, sheet_name="Satellite Assessment", index=False
    )

    boundary_queue.to_excel(
        writer, sheet_name="Boundary Verification", index=False
    )

    parent_queue.to_excel(
        writer, sheet_name="Parent Survey Overview", index=False
    )


# ---------------------------------------------------------
# 8. Add dropdowns and efficient formatting
# ---------------------------------------------------------

wb = load_workbook(OUT_FILE)

status_formula = '"' + ",".join(status_values) + '"'
level_formula = '"Village,Mandal,District,State"'
outcome_formula = (
    '"Verified,Incorrect Record,Boundary Mismatch,'
    'Unable to Verify,Not Applicable"'
)

for ws in wb.worksheets:
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    ws.sheet_view.showGridLines = False
    ws.row_dimensions[1].height = 32

    headers = {
        cell.value: cell.column
        for cell in ws[1]
        if cell.value is not None
    }

    # Style headers.
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="17365D")
        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True
        )

    # Add dropdowns to each independent issue workflow.
    for prefix in ["Crop", "GIS", "Satellite", "Boundary"]:
        status_col = f"{prefix}_Status"
        if status_col in headers:
            letter = get_column_letter(headers[status_col])
            validation = DataValidation(
                type="list",
                formula1=status_formula,
                allow_blank=False
            )
            ws.add_data_validation(validation)
            validation.add(f"{letter}2:{letter}{ws.max_row}")

        level_col = f"{prefix}_Officer_Level"
        if level_col in headers:
            letter = get_column_letter(headers[level_col])
            validation = DataValidation(
                type="list",
                formula1=level_formula,
                allow_blank=True
            )
            ws.add_data_validation(validation)
            validation.add(f"{letter}2:{letter}{ws.max_row}")

        outcome_col = f"{prefix}_Verification_Outcome"
        if outcome_col in headers:
            letter = get_column_letter(headers[outcome_col])
            validation = DataValidation(
                type="list",
                formula1=outcome_formula,
                allow_blank=True
            )
            ws.add_data_validation(validation)
            validation.add(f"{letter}2:{letter}{ws.max_row}")

    # Reasonable column widths without expensive cell-by-cell formatting.
    for column_cells in ws.iter_cols(
        min_row=1,
        max_row=min(ws.max_row, 100),
        max_col=ws.max_column
    ):
        letter = get_column_letter(column_cells[0].column)
        header = str(column_cells[0].value or "")

        if any(word in header for word in [
            "Remarks", "recommended_actions",
            "satellite_evidence_note", "recorded_crop_names"
        ]):
            width = 35
        elif len(header) > 25:
            width = 25
        else:
            width = max(14, len(header) + 2)

        ws.column_dimensions[letter].width = min(width, 35)


# ---------------------------------------------------------
# 9. Create live progress summary
# ---------------------------------------------------------

summary = wb.create_sheet("Workflow Progress", 0)
summary.sheet_view.showGridLines = False

summary["A1"] = "CROPMENTIS — ISSUE-LEVEL VERIFICATION CONTROL"
summary["A1"].font = Font(
    bold=True, color="FFFFFF", size=14
)
summary["A1"].fill = PatternFill(
    "solid", fgColor="17365D"
)
summary.merge_cells("A1:D1")

summary.append([
    "Workflow",
    "Required Records",
    "Pending",
    "Assigned",
])

workflow_rows = [
    ("Crop", "Crop_Status"),
    ("GIS", "GIS_Status"),
    ("Satellite", "Satellite_Status"),
    ("Boundary", "Boundary_Status"),
]

for workflow, status_header in workflow_rows:
    status_col = next(
        c.column
        for c in wb["Master Action Register"][1]
        if c.value == status_header
    )
    letter = get_column_letter(status_col)
    row = summary.max_row + 1

    summary.cell(row, 1, workflow)
    summary.cell(
        row, 2,
        f'=COUNTIF(\'Master Action Register\'!${letter}:${letter},'
        f'"<>Not Required")-1'
    )
    summary.cell(
        row, 3,
        f'=COUNTIF(\'Master Action Register\'!${letter}:${letter},'
        f'"Pending")'
    )
    summary.cell(
        row, 4,
        f'=COUNTIF(\'Master Action Register\'!${letter}:${letter},'
        f'"Assigned")'
    )

for cell in summary[2]:
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="2874A6")

summary["A9"] = "Workflow rule"
summary["A10"] = (
    "Each issue has its own status, officer assignment, verification, "
    "review and closure fields. Closing one issue does not close another."
)
summary.merge_cells("A10:D11")
summary["A10"].alignment = Alignment(
    wrap_text=True, vertical="top"
)

summary["A13"] = "Data integrity"
summary["A14"] = (
    "This workbook is a separate operational tracking copy. "
    "It does not modify the original government workbook, "
    "GIS geometry or satellite evidence. Satellite NDVI alone "
    "does not confirm crop species."
)
summary.merge_cells("A14:D15")
summary["A14"].alignment = Alignment(
    wrap_text=True, vertical="top"
)

summary.column_dimensions["A"].width = 28
summary.column_dimensions["B"].width = 22
summary.column_dimensions["C"].width = 18
summary.column_dimensions["D"].width = 18
summary.freeze_panes = "A3"

wb.save(OUT_FILE)

print("\nISSUE-LEVEL VERIFICATION WORKBOOK CREATED")
print(f"Master records: {len(df)}")
print(f"Crop verification rows: {len(crop_queue)}")
print(f"GIS reconciliation rows: {len(gis_queue)}")
print(f"Satellite assessment rows: {len(satellite_queue)}")
print(f"Boundary verification rows: {len(boundary_queue)}")
print(f"Unique parent surveys: {len(parent_queue)}")
print(f"\nOutput: {OUT_FILE.relative_to(ROOT)}")
