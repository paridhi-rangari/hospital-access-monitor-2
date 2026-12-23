"""Train and compare two models that spot suspicious record access."""
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import train_test_split

from features import FEATURES, build_features

DATA = Path(__file__).parent / "data"
MODEL_DIR = Path(__file__).parent / "models"
MODEL_DIR.mkdir(exist_ok=True)

THRESHOLD = 0.5   # a risk score of 50 or more creates an alert
RF_PARAMS = dict(n_estimators=150, max_depth=12, min_samples_leaf=3,
                 random_state=42, n_jobs=-1)


def report(name, y_true, y_pred):
    p, r, f, _ = precision_recall_fscore_support(
        y_true, y_pred, average="binary", zero_division=0)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
    print(f"\n{name}")
    print(f"  precision {p:.1%} | recall {r:.1%} | F1 {f:.1%}")
    print(f"  caught {tp} of {tp + fn} snooping cases; "
          f"{fp} false alarms among {tn + fp} normal accesses")


def main():
    logs = pd.read_csv(DATA / "access_logs.csv")
    staff = pd.read_csv(DATA / "staff.csv")
    patients = pd.read_csv(DATA / "patients.csv")

    df = build_features(logs, staff, patients)
    X = df[FEATURES]
    y = df["snooping_label"].astype(int)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, stratify=y, random_state=42)
    print(f"Training rows: {len(X_train)} | test rows: {len(X_test)} "
          f"| snooping share: {y.mean():.1%}")

    iso = IsolationForest(n_estimators=200, contamination=float(y.mean()),
                          random_state=42, n_jobs=-1)
    iso.fit(X_train)
    report("Isolation Forest (no labels used)", y_test,
           (iso.predict(X_test) == -1).astype(int))

    rf = RandomForestClassifier(**RF_PARAMS).fit(X_train, y_train)
    pred = (rf.predict_proba(X_test)[:, 1] >= THRESHOLD).astype(int)
    report("Random Forest (learns from labelled examples)", y_test, pred)

    test = df.loc[X_test.index].copy()
    test["caught"] = pred
    by_type = (test[test["snooping_label"].astype(bool)]
               .groupby("snooping_type")["caught"].mean())
    print("\nShare of each snooping type caught (Random Forest):")
    for kind, share in by_type.items():
        print(f"  {kind:<18} {share:.0%}")

    importance = pd.Series(rf.feature_importances_, index=FEATURES).sort_values(ascending=False)
    print("\nMost important signals:")
    for name, value in importance.head(6).items():
        print(f"  {name:<26} {value:.2f}")

    final = RandomForestClassifier(**RF_PARAMS).fit(X, y)
    joblib.dump({"model": final, "features": FEATURES, "threshold": THRESHOLD},
                MODEL_DIR / "risk_model.joblib", compress=3)
    print("\nSaved model to ml/models/risk_model.joblib")


if __name__ == "__main__":
    main()