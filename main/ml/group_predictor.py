import os
import joblib
from django.conf import settings

BASE_DIR = settings.BASE_DIR

MODEL_PATH = os.path.join(BASE_DIR, "main", "ml", "group_classifier.pkl")
VECTORIZER_PATH = os.path.join(BASE_DIR, "main", "ml", "tfidf_vectorizer.pkl")

group_model = joblib.load(MODEL_PATH)
vectorizer = joblib.load(VECTORIZER_PATH)


def predict_group(text: str) -> int:
    """
    Predict Group number from OCR text
    Returns: 1, 2, or 3
    """
    X = vectorizer.transform([text])
    prediction = group_model.predict(X)[0]  # "group1", "group2", "group3"

    if prediction == "group1":
        return 1
    if prediction == "group2":
        return 2
    if prediction == "group3":
        return 3

    return 0  # safety fallback

