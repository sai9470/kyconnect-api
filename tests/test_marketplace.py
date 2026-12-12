def test_public_jobs_and_talent(client):
    jobs = client.get("/api/v1/public/jobs")
    talent = client.get("/api/v1/public/talent")
    assert jobs.status_code == 200
    assert talent.status_code == 200
    assert isinstance(jobs.json(), list)
    assert len(talent.json()) >= 1


def test_create_job_and_list(client, auth_header):
    headers = auth_header()
    r = client.post(
        "/api/v1/jobs",
        headers=headers,
        json={
            "title": "Pytest Cloud Engineer",
            "location": "Remote",
            "employment_type": "C2C",
            "min_rate": 80,
            "max_rate": 100,
            "description": "Unit test job",
            "is_public": True,
        },
    )
    assert r.status_code == 200, r.text
    listed = client.get("/api/v1/jobs", headers=headers)
    titles = [j["title"] for j in listed.json()]
    assert "Pytest Cloud Engineer" in titles


def test_candidate_onboard_and_approval(client, auth_header):
    bench = auth_header("bench@kyconnect.demo", "Bench Sales")
    r = client.post(
        "/api/v1/candidates/onboard",
        headers=bench,
        json={
            "full_name": "Unit Test Candidate",
            "job_title": "Java Dev",
            "email": "utcand@test.com",
            "skills": ["Java", "Spring"],
            "experience_years": 5,
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "Pending"

    employer = auth_header("employer@kyconnect.demo", "Employer Admin")
    approvals = client.get("/api/v1/employer/approvals", headers=employer)
    assert approvals.status_code == 200
    pending = [a for a in approvals.json() if a["candidate_name"] == "Unit Test Candidate"]
    assert pending
    decided = client.patch(
        f"/api/v1/employer/approvals/{pending[0]['id']}?status_value=Approved",
        headers=employer,
    )
    assert decided.status_code == 200


def test_submittal_pipeline(client, auth_header):
    headers = auth_header("bench@kyconnect.demo", "Bench Sales")
    cand = client.post(
        "/api/v1/candidates",
        headers=headers,
        json={
            "full_name": "Pipeline Cand",
            "job_title": "React",
            "skills": ["React"],
            "is_hotlisted": True,
        },
    ).json()
    job = client.post(
        "/api/v1/jobs",
        headers=headers,
        json={"title": "React Req", "location": "Remote", "description": "x"},
    ).json()
    sub = client.post(
        "/api/v1/submittals",
        headers=headers,
        json={"job_id": job["id"], "candidate_id": cand["id"]},
    )
    assert sub.status_code == 200
    adv = client.patch(
        f"/api/v1/submittals/{sub.json()['id']}?stage=Interview",
        headers=headers,
    )
    assert adv.json()["stage"] == "Interview"


def test_seeker_apply(client, auth_header):
    recruiter = auth_header()
    job = client.post(
        "/api/v1/jobs",
        headers=recruiter,
        json={"title": "Seeker Apply Role", "location": "Remote", "description": "x"},
    ).json()
    seeker = auth_header("seeker@kyconnect.demo", "Job Seeker")
    applied = client.post(f"/api/v1/jobs/{job['id']}/applicants", headers=seeker)
    assert applied.status_code == 200
    mine = client.get("/api/v1/jobs/applications/mine", headers=seeker)
    assert any(a["job_id"] == job["id"] for a in mine.json())
