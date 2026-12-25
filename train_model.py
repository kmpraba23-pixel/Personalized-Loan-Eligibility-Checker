# ==========================================
# Import Required Libraries
# ==========================================

import pandas as pd

from sklearn.model_selection import train_test_split

from sklearn.preprocessing import LabelEncoder

from sklearn.tree import DecisionTreeClassifier

from sklearn.metrics import accuracy_score, classification_report

import joblib
# ==========================================
# Load Dataset
# ==========================================

df = pd.read_csv("dataset/loan_prediction.csv")

print("Dataset Loaded Successfully!")

print(df.head())
# ==========================================
# Dataset Information
# ==========================================

print("\nDataset Shape:")
print(df.shape)

print("\nColumn Names:")
print(df.columns)

print("\nMissing Values:")
print(df.isnull().sum())
# ==========================================
# Remove Loan_ID
# ==========================================

df.drop("Loan_ID", axis=1, inplace=True)
# ==========================================
# Separate Features and Target
# ==========================================

X = df.drop("Loan_Status", axis=1)

y = df["Loan_Status"]
# ==========================================
# Separate Features and Target
# ==========================================

X = df.drop("Loan_Status", axis=1)

y = df["Loan_Status"]
# ==========================================
# Encode Categorical Columns
# ==========================================

label_encoders = {}

# Encode all categorical columns in X
for column in X.select_dtypes(include=["object"]).columns:

    encoder = LabelEncoder()

    X[column] = encoder.fit_transform(X[column])

    label_encoders[column] = encoder

# Encode target column (Loan_Status)

target_encoder = LabelEncoder()

y = target_encoder.fit_transform(y)

label_encoders["Loan_Status"] = target_encoder

print("\nCategorical columns encoded successfully!")
# ==========================================
# Split Dataset
# ==========================================

X_train, X_test, y_train, y_test = train_test_split(

    X,
    y,

    test_size=0.20,

    random_state=42
)
# ==========================================
# Train Decision Tree Model
# ==========================================

model = DecisionTreeClassifier(

    criterion="gini",

    random_state=42,

    max_depth=6

)

model.fit(

    X_train,

    y_train
)
# ==========================================
# Predict
# ==========================================

y_pred = model.predict(X_test)
# ==========================================
# Model Accuracy
# ==========================================

accuracy = accuracy_score(

    y_test,

    y_pred
)

print("\nModel Accuracy : ", accuracy * 100)

print("\nClassification Report\n")

print(

    classification_report(

        y_test,

        y_pred
    )
)
# ==========================================
# Save Model
# ==========================================

joblib.dump(

    model,

    "models/loan_model.pkl"
)

joblib.dump(

    label_encoders,

    "models/label_encoders.pkl"
)

print("\nModel Saved Successfully!")
print("\n===== Categories in Dataset =====")

for col in label_encoders:
    print(f"\n{col}")
    print(label_encoders[col].classes_)