"""The export report must still be served after the ephemeral disk was cleared (a redeploy), like the other export files."""
from pathlib import Path
from conftest import drive, signup


def test_report_endpoint_survives_disk_wipe(app_client, env, monkeypatch):
    monkeypatch.setenv("VGOH_DB_BLOBS", "1")
    cl = app_client(); signup(cl)
    cl.ok("post", "/api/v1/providers/mock_a/connect", json={"label": "A", "config": {"initial_credits": 100}})
    p = cl.ok("post", "/api/v1/projects", json={"title": "Rep", "concept": "A cloud explains rain", "target_duration": 4, "resolution": "720p",
                                                 "scene_count": 1, "require_storyboard_approval": False})
    pid = p["id"]
    cl.ok("post", f"/api/v1/projects/{pid}/plan", json={})
    cl.ok("post", f"/api/v1/projects/{pid}/generate")
    drive(lambda: cl.ok("get", f"/api/v1/projects/{pid}")["status"] == "COMPLETED", timeout=100)
    st = cl.ok("get", f"/api/v1/projects/{pid}")
    exp = [e for e in st["exports"] if e["status"] == "DONE"][0]
    assert cl.get(f"/api/v1/projects/{pid}/report").status_code == 200
    from app.database.session import new_session
    from app.database.models import ExportJob
    db = new_session(); path = Path(db.get(ExportJob, exp["id"]).files["report"]); db.close()
    path.unlink()
    r = cl.get(f"/api/v1/projects/{pid}/report")
    assert r.status_code == 200 and "scenes" in r.json()
