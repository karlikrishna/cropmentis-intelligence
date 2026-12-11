
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

WORKBOOK = (
    ROOT / "data" / "government_records"
    / "KOUKUNTLA_SURVEYWS_data(5).xlsx"
)

df = pd.read_excel(WORKBOOK)

print("\n========== WORKBOOK DATE AUDIT ==========")

print("\nTotal records:", len(df))

# 1. Financial year and season
print("\n--- FINANCIAL YEAR / SEASON ---")

print(
    df.groupby(
        ["FinYear", "Season"],
        dropna=False
    ).size().to_string()
)

# 2. Last updated dates
print("\n--- LAST UPDATED ON ---")

if "LastUpdatedOn" in df.columns:

    dates = pd.to_datetime(
        df["LastUpdatedOn"],
        errors="coerce"
    )

    print("Earliest:", dates.min())
    print("Latest:", dates.max())

    print("\nMost common update dates:")

    print(
        dates.dt.date.value_counts()
        .head(20)
        .to_string()
    )

# 3. Sowing week values
print("\n--- SOWING WEEK ---")

if "SowingWeek" in df.columns:

    print(
        df["SowingWeek"]
        .fillna("BLANK")
        .astype(str)
        .value_counts()
        .head(30)
        .to_string()
    )

# 4. Current crop harvest dates
print("\n--- CURRENT CROP APPROX HARVEST DATE ---")

if "CurrentCrop_Apprx_HarvestDate" in df.columns:

    print(
        df["CurrentCrop_Apprx_HarvestDate"]
        .fillna("BLANK")
        .astype(str)
        .value_counts()
        .head(30)
        .to_string()
    )

# 5. Previous crop harvest dates
print("\n--- PREVIOUS CROP HARVEST DATE ---")

if "PreviousCrop_HarvestDate" in df.columns:

    print(
        df["PreviousCrop_HarvestDate"]
        .fillna("BLANK")
        .astype(str)
        .value_counts()
        .head(30)
        .to_string()
    )

# 6. Crop and season distribution
print("\n--- CURRENT CROP BY SEASON ---")

if "Current_Standing_Crop" in df.columns:

    print(
        pd.crosstab(
            df["Season"],
            df["Current_Standing_Crop"],
            dropna=False
        ).to_string()
    )

print("\n========== AUDIT COMPLETE ==========")
