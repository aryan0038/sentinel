import numpy as np
import pandas as pd

from src.features import FEATURES, add_rarity, base_features, rarity_table
from src.sigma_baseline import SigmaBaseline, _eval_condition


def _ev(name, t, user="u", src="iam.amazonaws.com", result="success", ua="aws-cli/2", file="f"):
    return dict(event_time=pd.Timestamp("2021-01-01 00:00", tz="UTC") + pd.Timedelta(seconds=t),
                event_name=name, user=user, event_source=src, result=result, user_agent=ua,
                user_type="IAMUser", read_only=None, source_file=file)


def test_burst_counts_only_past_and_inside_session():
    df = pd.DataFrame([_ev("ListUsers", 0), _ev("ListUsers", 10), _ev("ListUsers", 20),
                       _ev("ListUsers", 10, user="other")])
    d, f = base_features(df)
    mine = f[d.user == "u"].burst_5m.round(4).tolist()
    assert mine == [round(np.log1p(1), 4), round(np.log1p(2), 4), round(np.log1p(3), 4)]
    assert f[d.user == "other"].burst_5m.iloc[0] == np.log1p(1)


def test_failures_and_action_categories():
    df = pd.DataFrame([_ev("ConsoleLogin", 0, result="failure", src="signin.amazonaws.com"),
                       _ev("DeleteTrail", 5, src="cloudtrail.amazonaws.com"),
                       _ev("DescribeInstances", 9, src="ec2.amazonaws.com")])
    d, f = base_features(df)
    assert f.failures_10m.iloc[0] > 0 and f.act_login.iloc[0] == 1 and f.svc_signin.iloc[0] == 1
    assert f.act_destructive.iloc[1] == 1 and f.svc_logging.iloc[1] == 1
    assert f.act_read.iloc[2] == 1 and f.svc_ec2.iloc[2] == 1


def test_rarity_orders_unseen_above_common():
    counts, n = rarity_table(pd.Series(["A"] * 99 + ["B"]))
    d, f = base_features(pd.DataFrame([_ev("A", 0), _ev("Z", 1)]))
    out = add_rarity(f, d.event_name, counts, n)
    assert list(out.columns) == FEATURES and out.event_rarity.iloc[1] > out.event_rarity.iloc[0]


def test_condition_parser():
    a, b = np.array([1, 1, 0], bool), np.array([0, 1, 0], bool)
    s = {"selection": a, "filter_x": b, "filter_y": b}
    assert _eval_condition("selection and not filter_x", s).tolist() == [True, False, False]
    assert _eval_condition("selection and not 1 of filter*", s).tolist() == [True, False, False]
    assert _eval_condition("1 of selection*", s).tolist() == [True, True, False]


def test_real_rules_load_and_fire_on_cloudtrail_stop():
    sb = SigmaBaseline("data/raw/invictus/SigmaHQ AWS")
    assert len(sb.supported) >= 15
    df = pd.DataFrame({"event_source": ["cloudtrail.amazonaws.com", "s3.amazonaws.com"],
                       "event_name": ["StopLogging", "GetObject"],
                       "user_type": ["IAMUser", "IAMUser"], "error_code": [None, None]})
    assert sb.alerts(df).tolist() == [True, False]
