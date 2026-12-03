import pandas as pd
import os
import joblib

from sklearn.model_selection import train_test_split
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier

from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)


# ============================================================
# 1. FIND DATASET
# ============================================================

BASE_DIR = os.path.dirname(os.path.dirname(__file__))

DATASET_PATH = os.path.join(
    BASE_DIR,
    "data",
    "water_potability.csv"
)


# ============================================================
# 2. LOAD DATASET
# ============================================================

print("==========================================")
print("      WATER POTABILITY ML TRAINING")
print("==========================================")

df = pd.read_csv(DATASET_PATH)

print("\nDataset loaded successfully!")
print("Rows:", len(df))
print("Columns:", len(df.columns))


# ============================================================
# 3. DEFINE FEATURES AND TARGET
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

target = "Potability"


X = df[features]
y = df[target]


print("\nFeatures:")
print(features)

print("\nTarget:")
print(target)


# ============================================================
# 4. TRAIN / TEST SPLIT
# ============================================================

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)


print("\nTraining records:", len(X_train))
print("Testing records:", len(X_test))


# ============================================================
# 5. PREPROCESSING
# ============================================================

pipeline = Pipeline([
    (
        "imputer",
        SimpleImputer(strategy="median")
    ),

    (
        "scaler",
        StandardScaler()
    ),

    (
        "classifier",
        RandomForestClassifier(
            n_estimators=200,
            random_state=42
        )
    )
])


# ============================================================
# 6. TRAIN MODEL
# ============================================================

print("\nTraining model...")

pipeline.fit(X_train, y_train)

print("Model training completed!")


# ============================================================
# 7. MAKE PREDICTIONS
# ============================================================

y_pred = pipeline.predict(X_test)


# ============================================================
# 8. MODEL EVALUATION
# ============================================================

accuracy = accuracy_score(y_test, y_pred)

print("\n==========================================")
print("MODEL EVALUATION")
print("==========================================")

print("\nAccuracy:")
print(f"{accuracy * 100:.2f}%")


print("\nClassification Report:")
print(classification_report(y_test, y_pred))


print("\nConfusion Matrix:")
print(confusion_matrix(y_test, y_pred))


# ============================================================
# 9. SAVE MODEL
# ============================================================

MODEL_DIR = os.path.join(
    BASE_DIR,
    "model"
)

MODEL_PATH = os.path.join(
    MODEL_DIR,
    "water_quality_model.pkl"
)

joblib.dump(
    pipeline,
    MODEL_PATH
)


print("\n==========================================")
print("MODEL SAVED SUCCESSFULLY!")
print("==========================================")

print("\nSaved model:")
print(MODEL_PATH)

print("\nTraining process completed successfully!")