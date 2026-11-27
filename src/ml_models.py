"""Machine learning part (W7-W8 methods: decision tree, k-NN).

Model A - "Which city was this day?"
    A day's behaviour (steps, distance, flights, weekday) -> base city.
    If behaviour differs by city, a model should beat the majority-class baseline.
    A1: activity only, all 4 cities.
    A2: activity + my own spending, 3 cities (Manisa left out: family paid there).

Model B - "What did I buy in Leoben?"
    The TEB EUR export has no merchant names. Train on Stockholm + Istanbul purchases
    (category known) using amount (relative to the city's median), local hour and weekday,
    then predict a category for every Leoben purchase. Clearly an estimate.
    RESULT (22 Nov 2026): it does NOT beat the majority baseline (0.67-0.69 vs 0.67), so
    amount + time alone cannot recover the category -> Leoben stays "unknown" in the
    analysis; this is reported as a negative result.
"""
import os
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, GroupKFold, cross_val_predict, cross_val_score
from sklearn.tree import DecisionTreeClassifier, export_text
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.dummy import DummyClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, classification_report

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "data", "processed")
OUT = os.path.join(HERE, "..", "results")
os.makedirs(OUT, exist_ok=True)
CV = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)


def evaluate(name, X, y, labels):
    models = {
        "baseline (majority)": DummyClassifier(strategy="most_frequent"),
        "decision tree (depth 3)": DecisionTreeClassifier(max_depth=3, random_state=42),
        "k-NN (k=7, scaled)": make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=7)),
    }
    print(f"\n=== {name}  (n={len(y)}, classes={dict(y.value_counts())})")
    rows = []
    for m_name, m in models.items():
        pred = cross_val_predict(m, X, y, cv=CV)
        acc = accuracy_score(y, pred)
        rows.append((m_name, acc))
        print(f"{m_name:26s} 5-fold CV accuracy = {acc:.2f}")
    # confusion matrix of the tree (easiest to explain)
    pred = cross_val_predict(models["decision tree (depth 3)"], X, y, cv=CV)
    cm = pd.DataFrame(confusion_matrix(y, pred, labels=labels), index=labels, columns=labels)
    print("confusion matrix (rows = true city, cols = predicted):")
    print(cm.to_string())
    tree = DecisionTreeClassifier(max_depth=3, random_state=42).fit(X, y)
    print("tree rules:\n" + export_text(tree, feature_names=list(X.columns), decimals=0))
    return pd.DataFrame(rows, columns=["model", "cv_accuracy"]).assign(task=name)


def model_a():
    d = pd.read_csv(os.path.join(D, "daily.csv"), parse_dates=["date"])
    d = d[(d.day_type == "base") & ~d.health_missing].copy()
    d["weekday_num"] = d.date.dt.weekday
    act = ["steps", "distance_km", "flights", "weekday_num"]
    res = [evaluate("A1 city from activity (4 cities)", d[act], d.base,
                    ["Istanbul", "Manisa", "Leoben", "Stockholm"])]
    # robustness: neighbouring days are similar, so random folds can be optimistic.
    # Keep whole calendar weeks together (a week is either all train or all test).
    weeks = d.date.dt.strftime("%G-%V")
    acc = cross_val_score(DecisionTreeClassifier(max_depth=3, random_state=42), d[act], d.base,
                          cv=GroupKFold(n_splits=5), groups=weeks).mean()
    print(f"decision tree, week-blocked CV accuracy = {acc:.2f}")
    imp = DecisionTreeClassifier(max_depth=3, random_state=42).fit(d[act], d.base).feature_importances_
    print("feature importance:", dict(zip(act, imp.round(2))))
    print("median flights climbed per day:", d.groupby("base").flights.median().to_dict())
    r = d[d.spending_reliable & (d.base != "Manisa")]
    feats = act + ["spend_eur_everyday", "n_card_txns"]
    res.append(evaluate("A2 city from activity + spending (3 cities)", r[feats], r.base,
                        ["Istanbul", "Leoben", "Stockholm"]))
    return pd.concat(res)


def model_b():
    t = pd.read_csv(os.path.join(D, "transactions.csv"), parse_dates=["date"])
    t = t[t.is_everyday & (t.spend_eur > 0) & (t.day_type == "base") & t.local_hour.notna()].copy()
    t["weekday_num"] = t.date.dt.weekday
    # price levels differ a lot between countries -> use amount relative to the city's median
    t["rel_amount"] = t.spend_eur / t.groupby("base").spend_eur.transform("median")
    t["log_rel_amount"] = np.log(t.rel_amount)
    simple = {"convenience_vending": "food_drink", "groceries": "groceries", "food_drink": "food_drink",
              "transport_local": "transport", "shopping_clothes_beauty": "shopping"}
    t["cat"] = t.category.map(simple)
    feats = ["log_rel_amount", "local_hour", "weekday_num"]
    train = t[t.base.isin(["Stockholm", "Istanbul"]) & t.cat.notna()]
    X, y = train[feats], train.cat
    print(f"\n=== B category from (relative amount, hour, weekday)  n={len(y)}  {dict(y.value_counts())}")
    accs = []
    for name, m in {"baseline (majority)": DummyClassifier(strategy="most_frequent"),
                    "decision tree (depth 4)": DecisionTreeClassifier(max_depth=4, min_samples_leaf=10, random_state=42),
                    "k-NN (k=15, scaled)": make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=15))}.items():
        pred = cross_val_predict(m, X, y, cv=CV)
        accs.append((name, accuracy_score(y, pred)))
        print(f"{name:26s} 5-fold CV accuracy = {accuracy_score(y, pred):.2f}")
    tree = DecisionTreeClassifier(max_depth=4, min_samples_leaf=10, random_state=42).fit(X, y)
    print(classification_report(y, cross_val_predict(tree, X, y, cv=CV), zero_division=0))
    leo = t[t.base == "Leoben"].copy()
    leo["predicted_category"] = tree.predict(leo[feats])
    leo["confidence"] = tree.predict_proba(leo[feats]).max(axis=1).round(2)
    leo["local_hour"] = leo.local_hour.round(2)  # keep the file identical across library versions
    leo[["txn_id", "date", "local_hour", "spend_eur", "predicted_category", "confidence"]].to_csv(
        os.path.join(OUT, "leoben_predicted_categories.csv"), index=False)
    share = leo.groupby("predicted_category").spend_eur.sum() / leo.spend_eur.sum() * 100
    print("Leoben estimated spending mix (% of EUR):", share.round(0).to_dict())
    known = train.groupby(["base", "cat"]).spend_eur.sum().unstack(0)
    print("for comparison (% of EUR):\n" + (known / known.sum() * 100).round(0).to_string())
    return pd.DataFrame(accs, columns=["model", "cv_accuracy"]).assign(task="B category of a purchase")


if __name__ == "__main__":
    res = pd.concat([model_a(), model_b()])
    res.round(3).to_csv(os.path.join(OUT, "ml_accuracy.csv"), index=False)
