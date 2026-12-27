import numpy as np
import pandas as pd

from src.engine import describe_feature, reasons
from src.features import FEATURES


def _x(**vals):
    row = {f: 0.0 for f in FEATURES}
    row.update(vals)
    return pd.DataFrame([row])


def test_counts_use_real_numbers_and_threshold():
    X = _x(burst_5m=np.log1p(40), failures_10m=np.log1p(1), act_destructive=1)
    imp = np.zeros((1, len(FEATURES)))
    imp[0, FEATURES.index("burst_5m")] = 3
    imp[0, FEATURES.index("failures_10m")] = 2   # only 1 failure -> must not be phrased
    imp[0, FEATURES.index("act_destructive")] = 1
    r = reasons(X, pd.Series(["DeleteTrail"]), imp)[0]
    assert "40 calls within 5 minutes" in r and "failed calls" not in r and "deletes, stops" in r


def test_absent_features_are_not_stated():
    X = _x(act_read=1)
    imp = np.zeros((1, len(FEATURES)))
    imp[0, FEATURES.index("act_write")] = 9   # high importance but value 0
    imp[0, FEATURES.index("act_read")] = 1
    r = reasons(X, pd.Series(["ListUsers"]), imp)[0]
    assert "creates or changes" not in r and "reads or lists" in r


def test_rarity_names_the_call():
    assert "'CreateKey' is rare" in describe_feature("event_rarity", 5.0, "CreateKey")
