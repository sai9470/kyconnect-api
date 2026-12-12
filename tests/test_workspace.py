def test_notifications_and_analytics(client, auth_header):
    headers = auth_header()
    notes = client.get("/api/v1/notifications", headers=headers)
    assert notes.status_code == 200
    client.post("/api/v1/notifications/read-all", headers=headers)
    analytics = client.get("/api/v1/analytics/overview", headers=headers)
    assert analytics.status_code == 200
    body = analytics.json()
    assert "jobs_active" in body


def test_chat_thread_messages(client, auth_header):
    headers = auth_header()
    t = client.post("/api/v1/chats/threads?subject=Unit%20Chat", headers=headers)
    assert t.status_code == 200
    tid = t.json()["id"]
    m = client.post(
        f"/api/v1/chats/threads/{tid}/messages",
        headers=headers,
        json={"text": "hello from unit test"},
    )
    assert m.status_code == 200
    listed = client.get(f"/api/v1/chats/threads/{tid}/messages", headers=headers)
    assert listed.json()[0]["text"] == "hello from unit test"


def test_document_upload_stub(client, auth_header):
    headers = auth_header()
    files = {"file": ("resume.pdf", b"%PDF-1.4 unit-test", "application/pdf")}
    r = client.post("/api/v1/documents?doc_type=resume", headers=headers, files=files)
    assert r.status_code == 200, r.text
    assert r.json()["file_name"] == "resume.pdf"


def test_settings_patch(client, auth_header):
    headers = auth_header()
    r = client.patch("/api/v1/settings?theme=dark", headers=headers)
    assert r.status_code == 200
    s = client.get("/api/v1/settings", headers=headers)
    assert s.status_code == 200


def test_assessments_flow(client, auth_header):
    headers = auth_header("seeker@kyconnect.demo", "Job Seeker")
    listed = client.get("/api/v1/assessments/mine", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) >= 1
    aid = listed.json()[0]["id"]
    started = client.post(f"/api/v1/assessments/{aid}/start", headers=headers)
    assert started.json()["status"] == "in_progress"
    submitted = client.post(f"/api/v1/assessments/{aid}/submit?score=90", headers=headers)
    assert submitted.json()["status"] == "passed"


def test_hm_and_admin_endpoints(client, auth_header):
    hm = auth_header("hm@kyconnect.demo", "Hiring Manager")
    assert client.get("/api/v1/hm/shortlists", headers=hm).status_code == 200
    sc = client.post(
        "/api/v1/hm/scorecards?candidate_name=Surendra&score=4&feedback=strong",
        headers=hm,
    )
    assert sc.status_code == 200

    admin = auth_header("admin@kyconnect.demo", "Platform Admin")
    assert client.get("/api/v1/admin/trust", headers=admin).status_code == 200
    idv = client.post("/api/v1/admin/trust/idv", headers=admin)
    assert idv.status_code == 200
    assert idv.json().get("stub") is True


def test_subscription_checkout_stub(client, auth_header):
    headers = auth_header("employer@kyconnect.demo", "Employer Admin")
    r = client.post("/api/v1/employer/subscription/checkout?plan=Growth", headers=headers)
    assert r.status_code == 200
    assert r.json().get("stub") is True


def test_integrations_status(client):
    r = client.get("/api/v1/integrations/status")
    assert r.status_code == 200
    body = r.json()
    assert body["linkedin_oauth"] is False
    assert body["stripe"] is False
