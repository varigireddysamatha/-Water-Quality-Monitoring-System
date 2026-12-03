import pandas as pd
import os


# Dataset location
file_path = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "data",
    "water_potability.csv"
)


print("========================================")
print("      WATER POTABILITY DATASET")
print("========================================")

# Check whether file exists
if not os.path.exists(file_path):
    print("ERROR: Dataset file not found!")
    print("Expected location:")
    print(file_path)
    exit()

# Load dataset
df = pd.read_csv(file_path)

print("\nDataset loaded successfully!")

print("\nNumber of rows:", len(df))
print("Number of columns:", len(df.columns))

print("\nColumn names:")
for column in df.columns:
    print("-", column)

print("\nFirst 5 records:")
print(df.head())

print("\nMissing values:")
print(df.isnull().sum())

print("\nData types:")
print(df.dtypes)

if "Potability" in df.columns:
    print("\nPotability distribution:")
    print(df["Potability"].value_counts())

print("\n========================================")
print("Dataset inspection completed")
print("========================================")