
import pandas as pd

file = "outputs/reports/kaukuntla_reconciliation.xlsx"

xls = pd.ExcelFile(file)

print("CROPMЕNTIS REPORT SHEETS")
print(xls.sheet_names)

print("\n===== PARENT CANDIDATES =====")

df = pd.read_excel(file, sheet_name="Parent_Candidates")

print("Total candidates:", len(df))
print(df.to_string(index=False))

print("\n===== EXACT GIS MATCHES =====")

gis = pd.read_excel(file, sheet_name="Exact_Matched_GIS")

print("Matched GIS features:", len(gis))
print(gis.head(15).to_string(index=False))
