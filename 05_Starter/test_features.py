import pandas as pd
import numpy as np
from src.features import add_features, build_pipeline, TARGET, LEAKS

d = pd.read_csv("../03_Data/csv/attrition_dataset.csv")
a = pd.read_csv("../03_Data/csv/attendance_monthly_features.csv")
p = pd.read_csv("../03_Data/csv/payroll_monthly_features.csv")
data = add_features(d, a, p)

pipe = build_pipeline().fit(data)
rows = data.sample(3, random_state=1).drop(columns=[TARGET])
X = pipe.transform(rows)
X = X.toarray() if hasattr(X, "toarray") else X

assert X.shape[0] == 3, "expected 3 rows out"
assert not np.isnan(X).any(), "NaN left in output"
used = set(pipe.named_steps["columns"].feature_names_in_)
chosen = set(c for _, _, cols in pipe.named_steps["columns"].transformers_ if cols != "drop" for c in cols)
assert TARGET not in chosen, "target used as input"
assert not (set(LEAKS) & chosen), "leak column used"
print("3-row test passed. Output shape:", X.shape)
print(X[:, :5].round(2))
