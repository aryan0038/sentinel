import pandas as pd

from src.labels import dedupe, label_events, mask, ua_family


def _row(**kw):
    base = dict(event_time=pd.Timestamp("2021-01-12 06:00", tz="UTC"), user="u", user_type="IAMUser",
                event_source="ec2.amazonaws.com", event_name="DescribeInstances", region="us-east-1",
                source_ip="1.2.3.4", result="success", error_code=None, read_only=True,
                account_id="1", user_agent="aws-cli/2", arn="a", principal_id="p", access_key_id="k",
                collection="splunk", source_file="splunk/attack_techniques_T1562.007_aws_create_acl_x.json",
                technique_id="T1562.007", label_scope="dataset", stratus_marker=False, event_id="e1")
    base.update(kw)
    return base


def test_mixed_file_separates_attack_from_background():
    df = pd.DataFrame([_row(), _row(event_name="CreateNetworkAcl"), _row(event_name="DescribeNetworkAcls")])
    out = label_events(df)
    assert out.label.tolist() == ["normal", "attack", "normal"]
    assert out.attack_technique.tolist() == [None, "T1562.007", None]


def test_duplicates_across_files_collapse_and_attack_wins():
    a = _row(event_name="CreateNetworkAcl")
    b = _row(event_name="CreateNetworkAcl", source_file="splunk/attack_techniques_T1562.007_aws_delete_acl_x.json")
    out = dedupe(label_events(pd.DataFrame([a, b])))
    assert len(out) == 1 and out.label.iloc[0] == "attack" and out.n_copies.iloc[0] == 2


def test_repeated_calls_with_reused_ids_are_not_duplicates():
    rows = [_row(event_id="same") for _ in range(3)]  # same ID repeated inside ONE file
    out = dedupe(label_events(pd.DataFrame(rows)))
    assert len(out) == 3


def test_stratus_marker_is_attack_and_non_marker_unlabelled():
    inv = dict(collection="invictus", source_file="invictus/CloudTrail/x.json", technique_id=None)
    df = pd.DataFrame([_row(**inv, stratus_marker=True), _row(**inv, event_name="GetUser")])
    out = label_events(df)
    assert out.label.tolist() == ["attack", "unlabelled"]


def test_masking_removes_environment_fields_and_hides_stratus_tool():
    assert ua_family("stratus-red-team_abc") == "sdk"
    m = mask(label_events(pd.DataFrame([_row()])))
    for col in ["user", "account_id", "user_agent", "arn", "source_file", "stratus_marker"]:
        assert col not in m.columns
    assert m.ip_net.iloc[0] == "1.2.3.0"
