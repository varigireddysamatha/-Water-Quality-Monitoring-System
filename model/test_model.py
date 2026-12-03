import pandas as pd
import joblib
import os


# ============================================================
# 1. PROJECT PATHS
# ============================================================

BASE_DIR = os.path.dirname(os.path.dirname(__file__))

DATASET_PATH = os.path.join(
    BASE_DIR,
    "data",
    "water_potability.csv"
)

MODEL_PATH = os.path.join(
    BASE_DIR,
    "model",
    "water_quality_model.pkl"
)


# ============================================================
# 2. LOAD DATASET
# ============================================================

df = pd.read_csv(DATASET_PATH)


# ============================================================
# 3. FEATURES USED BY THE MODEL
# ============================================================

features = [
    "ph",
    "Hardness",
    "Solids",
    "Chloramines",
    "Sulfate",
    "Conductivity",
    "Organic_carbon",
    "Trihalomethanes",
    "Turbidity"
]


# ============================================================
# 4. LOAD SAVED MODEL
# ============================================================

model = joblib.load(MODEL_PATH)

print("==========================================")
print("       SAVED MODEL TEST")
print("==========================================")

print("\nModel loaded successfully!")


# ============================================================
# 5. TAKE ONE SAMPLE FROM DATASET
# ============================================================

sample = df[features].iloc[[1]]

actual_value = df["Potability"].iloc[1]


# ============================================================
# 6. MAKE PREDICTION
# ============================================================

prediction = model.predict(sample)[0]

probability = model.predict_proba(sample)[0]


# ============================================================
# 7. DISPLAY INPUT VALUES
# ============================================================

print("\nInput water-quality values:")

for feature in features:
    print(f"{feature}: {sample.iloc[0][feature]}")


# ============================================================
# 8. DISPLAY RESULT
# ============================================================

print("\nActual dataset value:")
print(actual_value)

print("\nPredicted Potability:")
print(prediction)

print("\nPrediction probability:")
print(probability)


if prediction == 1:
    print("\nResult: POTABLE")
else:
    print("\nResult: NOT POTABLE")


print("\n==========================================")
print("Model testing completed successfully!")
print("==========================================")