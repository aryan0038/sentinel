from fastapi.testclient import TestClient
from backend.main import app

c = TestClient(app)

def test_health_overview():
    assert c.get("/api/health").json()["status"] == "ok"
    o = c.get("/api/overview").json()
    assert o["dataset"]["total"] == 31800 and o["features"] == 29

def test_replay_and_evidence():
    r = c.get("/api/replay").json()
    assert set(r["thresholds"]) == {"if1", "if5", "ae1", "ae5"} and r["events"]
    e = c.get("/api/evidence").json()
    assert abs(e["roc"]["Autoencoder"]["auc"] - e["results"]["auc"]["all attacks"]["Autoencoder"]["roc_auc"]) < 0.01

def test_upload_validation():
    assert c.post("/api/upload", files={"file": ("x.exe", b"{}")}).status_code == 415
    assert c.post("/api/upload", files={"file": ("x.json", b"")}).status_code == 422
    assert c.post("/api/upload", files={"file": ("x.json", b"{}")}, data={"detector": "bogus"}).status_code == 422

def test_upload_sample():
    r = c.post("/api/upload/sample/kms", data={"detector": "Autoencoder", "budget": "0.01"})
    assert r.status_code == 200 and r.json()["summary"]["events_total"] > 400
