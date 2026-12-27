import json
from pathlib import Path

from src.parse_cloudtrail import _iter_events, parse_event, parse_path

EV = {
    "eventTime": "2022-08-05T10:13:16Z",
    "eventSource": "signin.amazonaws.com",
    "eventName": "ConsoleLogin",
    "awsRegion": "us-east-1",
    "sourceIPAddress": "1.2.3.4",
    "userAgent": "Mozilla/5.0",
    "errorMessage": "Failed authentication",
    "responseElements": {"ConsoleLogin": "Failure"},
    "userIdentity": {"type": "IAMUser", "userName": "alice", "accountId": "111"},
}


def test_failure_and_user():
    row = parse_event(EV, {})
    assert row["user"] == "alice" and row["result"] == "failure"


def test_success_when_no_error():
    ev = {**EV, "errorMessage": None, "responseElements": {"ConsoleLogin": "Success"}}
    assert parse_event(ev, {})["result"] == "success"


def test_user_falls_back_to_arn_tail():
    ev = {**EV, "userIdentity": {"type": "AssumedRole", "arn": "arn:aws:sts::1:assumed-role/r/bob"}}
    assert parse_event(ev, {})["user"] == "bob"


def test_stratus_marker():
    ev = {**EV, "userAgent": "stratus-red-team_abc"}
    assert parse_event(ev, {})["stratus_marker"] is True


def test_layouts(tmp_path: Path):
    (tmp_path / "records.json").write_text(json.dumps({"Records": [EV, EV]}))
    (tmp_path / "lines.json").write_text(json.dumps(EV) + "\n" + json.dumps(EV) + "\n")
    (tmp_path / "array.json").write_text(json.dumps([EV]))
    assert len(list(_iter_events(tmp_path / "records.json"))) == 2
    assert len(list(_iter_events(tmp_path / "lines.json"))) == 2
    assert len(list(_iter_events(tmp_path / "array.json"))) == 1


def test_timestamp_in_filename_is_not_a_technique(tmp_path: Path):
    f = tmp_path / "218007301253_CloudTrail_us-east-1_20230710T1145Z_abc.json"
    f.write_text(json.dumps({"Records": [EV]}))
    assert parse_path(f, "invictus", tmp_path)[0]["technique_id"] is None


def test_technique_from_path(tmp_path: Path):
    d = tmp_path / "attack_techniques" / "T1110.003" / "x"
    d.mkdir(parents=True)
    f = d / "e.json"
    f.write_text(json.dumps(EV))
    rows = parse_path(f, "splunk", tmp_path)
    assert rows[0]["technique_id"] == "T1110.003" and rows[0]["label_scope"] == "dataset"
