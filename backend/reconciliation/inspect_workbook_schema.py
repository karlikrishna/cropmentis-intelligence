
from pathlib import Path
import pandas as pd

workbook = Path(
    "data/government_records/KOUKUNTLA_SURVEYWS_data(5).xlsx"
)

df = pd.read_excel(workbook)

print("\nWORKBOOK INFORMATION")
print("Rows:", len(df))
print("Columns:", len(df.columns))

# Sensitive farmer information must never be printed.
sensitive = {
    "farmername",
    "fathername",
    "mobileno",
    "ppbno"
}

print("\nCOLUMN NAMES AND DATA TYPES")

for column in df.columns:
    print(f"{column}: {df[column].dtype}")

print("\nSAFE SAMPLE RECORDS")

safe_columns = [
    column for column in df.columns
    if str(column).strip().lower() not in sensitive
]

print(df[safe_columns].head(5).to_string(index=False))

print("\nMISSING VALUES BY COLUMN")

for column in safe_columns:
    missing = int(df[column].isna().sum())
    if missing:
        print(f"{column}: {missing} missing")

print("\nWORKBOOK SCHEMA INSPECTION COMPLETE")
