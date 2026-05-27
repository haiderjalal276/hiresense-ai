from pathlib import Path

import joblib
import numpy as np


MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "resume_classifier.joblib"
MODEL_NOT_TRAINED_MESSAGE = "Model not trained yet. Run python train_model.py first."

_model = None


def _load_model():
    global _model

    if _model is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(MODEL_NOT_TRAINED_MESSAGE)
        _model = joblib.load(MODEL_PATH)

    return _model


def _normalize_scores(scores):
    scores = np.array(scores, dtype=float)
    exp_scores = np.exp(scores - scores.max())
    return exp_scores / exp_scores.sum()


def predict_category(text: str) -> dict:
    if not text or not text.strip():
        return {"predicted_category": "UNKNOWN", "top_predictions": []}

    model = _load_model()
    predicted_category = str(model.predict([text])[0])

    classifier = model.named_steps["classifier"]
    scores = classifier.decision_function(model.named_steps["tfidf"].transform([text]))[0]
    classes = classifier.classes_

    top_indexes = np.argsort(scores)[-3:][::-1]
    top_scores = scores[top_indexes]
    normalized_scores = _normalize_scores(top_scores)

    top_predictions = [
        {
            "category": str(classes[index]),
            "score": round(float(score), 4),
            "normalized_score": round(float(normalized_score), 4),
        }
        for index, score, normalized_score in zip(
            top_indexes, top_scores, normalized_scores
        )
    ]

    return {
        "predicted_category": predicted_category,
        "top_predictions": top_predictions,
    }
