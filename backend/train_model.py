from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = Path(__file__).resolve().parent
MODEL_PATH = BACKEND_DIR / "models" / "resume_classifier.joblib"
REQUIRED_COLUMNS = {"Resume_str", "Category"}


def find_resume_csv() -> Path:
    csv_files = sorted(PROJECT_ROOT.rglob("*.csv"))

    for csv_path in csv_files:
        try:
            columns = set(pd.read_csv(csv_path, nrows=0).columns)
        except Exception:
            continue

        if REQUIRED_COLUMNS.issubset(columns):
            return csv_path

    raise FileNotFoundError(
        "Could not find a CSV file with Resume_str and Category columns."
    )


def load_and_clean_data(csv_path: Path) -> tuple[pd.Series, pd.Series]:
    data = pd.read_csv(csv_path)
    print(f"Total rows before cleaning: {len(data)}")

    data = data.dropna(subset=["Resume_str", "Category"])
    data["Resume_str"] = data["Resume_str"].astype(str).str.strip()
    data["Category"] = data["Category"].astype(str).str.strip()
    data = data[(data["Resume_str"] != "") & (data["Category"] != "")]
    data = data.drop_duplicates(subset=["Resume_str"])

    print(f"Total rows after cleaning: {len(data)}")
    print(f"Number of categories: {data['Category'].nunique()}")
    print("Category distribution:")
    print(data["Category"].value_counts())

    return data["Resume_str"], data["Category"]


def split_data(texts: pd.Series, labels: pd.Series):
    try:
        return train_test_split(
            texts,
            labels,
            test_size=0.2,
            random_state=42,
            stratify=labels,
        )
    except ValueError as exc:
        print(f"Stratified split skipped: {exc}")
        return train_test_split(texts, labels, test_size=0.2, random_state=42)


def train_model() -> None:
    csv_path = find_resume_csv()
    print(f"Using CSV file: {csv_path}")

    texts, labels = load_and_clean_data(csv_path)
    x_train, x_test, y_train, y_test = split_data(texts, labels)

    pipeline = Pipeline(
        steps=[
            ("tfidf", TfidfVectorizer(stop_words="english", max_features=50000)),
            ("classifier", LinearSVC()),
        ]
    )

    pipeline.fit(x_train, y_train)
    predictions = pipeline.predict(x_test)

    accuracy = accuracy_score(y_test, predictions)
    print(f"Accuracy: {accuracy:.4f}")
    print("Classification report:")
    print(classification_report(y_test, predictions))

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODEL_PATH)
    print(f"Saved model to: {MODEL_PATH}")


if __name__ == "__main__":
    train_model()
