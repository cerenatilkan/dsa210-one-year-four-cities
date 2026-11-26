"""Export the city decision tree for the "Which city am I in?" game on the site.

The game asks a visitor for steps and flights climbed. Model A in ml_models.py found that
steps and weekday get zero importance (distance carries the same information as steps),
so the game uses a depth-3 tree on distance + flights only. Steps are turned into distance
with my own median stride.

Output: docs/city_tree.json (nested nodes; leaves hold the number of my days per city)
"""
import os
import json
import pandas as pd
from sklearn.tree import DecisionTreeClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "data", "processed")
OUT = os.path.join(HERE, "..", "docs", "city_tree.json")
FEATS = ["distance_km", "flights"]

d = pd.read_csv(os.path.join(D, "daily.csv"))
d = d[(d.day_type == "base") & ~d.health_missing]
X, y = d[FEATS], d.base

tree = DecisionTreeClassifier(max_depth=3, random_state=42).fit(X, y)
acc = cross_val_score(DecisionTreeClassifier(max_depth=3, random_state=42), X, y,
                      cv=StratifiedKFold(5, shuffle=True, random_state=42)).mean()
baseline = y.value_counts(normalize=True).max()
walking = d[d.steps > 500]
stride = float((walking.distance_km / walking.steps).median())

t = tree.tree_
classes = list(tree.classes_)


def node(i):
    if t.children_left[i] == -1:  # leaf: counts of training days per city
        # sklearn >= 1.4 stores fractions in value; multiply back by the node's sample count
        counts = t.value[i][0] / t.value[i][0].sum() * t.n_node_samples[i]
        return {"days": {c: int(round(v)) for c, v in zip(classes, counts)}}
    return {"feature": FEATS[t.feature[i]], "threshold": round(float(t.threshold[i]), 3),
            "left": node(t.children_left[i]), "right": node(t.children_right[i])}


out = {"model": "DecisionTreeClassifier(max_depth=3), features: distance_km, flights",
       "n_days": int(len(y)), "cv_accuracy": round(float(acc), 3), "baseline_accuracy": round(float(baseline), 3),
       "km_per_step": round(stride, 6), "classes": classes, "tree": node(0)}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w") as f:
    json.dump(out, f, indent=1)
print(f"saved docs/city_tree.json  (5-fold CV accuracy {acc:.2f}, baseline {baseline:.2f}, {stride*1000:.3f} m/step)")
