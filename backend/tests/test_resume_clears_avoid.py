"""After a provider timeout the scene avoids that provider. If it is the only one connected the project pauses; the user's Resume must
let that provider be tried again, otherwise the project can never finish."""
from conftest import drive, signup


def test_resume_lets_the_only_provider_be_retried(app_client, env, monkeypatch):
    from app.workflows import engine
    from app.database.session import new_session
    from app.database.models import VideoScene
    monkeypatch.setattr(engine, "WAIT_SECONDS", 0.0)
    monkeypatch.setenv("VGOH_MAX_PROVIDER_WAITS", "3")
    cl = app_client(); signup(cl)
    cl.ok("post", "/api/v1/providers/mock_a/connect", json={"label": "A", "config": {"initial_credits": 100}})
    p = cl.ok("post", "/api/v1/projects", json={"title": "Avoid", "concept": "A cloud explains rain", "target_duration": 8, "resolution": "720p",
                                                 "scene_count": 2, "require_storyboard_approval": False})
    pid = p["id"]
    cl.ok("post", f"/api/v1/projects/{pid}/plan", json={})
    db = new_session()
    for s in db.query(VideoScene).filter_by(project_id=pid).all():
        s.avoid_providers = ["mock_a"]       # as left behind by a GENERATION_TIMEOUT
        s.retries = 1
    db.commit(); db.close()
    cl.ok("post", f"/api/v1/projects/{pid}/generate")
    drive(lambda: cl.ok("get", f"/api/v1/projects/{pid}")["status"] == "PAUSED", timeout=60)
    cl.ok("post", f"/api/v1/projects/{pid}/resume")
    drive(lambda: cl.ok("get", f"/api/v1/projects/{pid}")["status"] == "COMPLETED", timeout=100)
