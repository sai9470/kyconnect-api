def test_login_success(client, auth_header):
    headers = auth_header()
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "recruiter@kyconnect.demo"
    assert me.json()["role"] == "Recruiter"


def test_login_wrong_password(client):
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "recruiter@kyconnect.demo", "password": "wrong", "role": "Recruiter"},
    )
    assert r.status_code == 401


def test_register_and_me(client):
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new.recruiter@example.com",
            "password": "Password123!",
            "full_name": "New Recruiter",
            "role": "Recruiter",
            "company_name": "Acme Staffing",
        },
    )
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["full_name"] == "New Recruiter"


def test_end_client_cannot_self_register(client):
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": "client.new@example.com",
            "password": "Password123!",
            "full_name": "Client",
            "role": "End Client",
            "company_name": "Client Co",
        },
    )
    assert r.status_code == 400, r.text


def test_forgot_password_stub(client):
    r = client.post("/api/v1/auth/forgot-password", json={"email": "recruiter@kyconnect.demo"})
    assert r.status_code == 200
    assert "reset" in r.json()["message"].lower() or "sent" in r.json()["message"].lower()


def test_linkedin_stub_callback(client):
    r = client.post("/api/v1/auth/oauth/linkedin/callback?code=stub&role=Recruiter")
    assert r.status_code == 200
    assert "access_token" in r.json()


def test_all_demo_roles_login(client):
    roles = [
        ("recruiter@kyconnect.demo", "Recruiter"),
        ("bench@kyconnect.demo", "Bench Sales"),
        ("seeker@kyconnect.demo", "Job Seeker"),
        ("employer@kyconnect.demo", "Employer Admin"),
        ("hm@kyconnect.demo", "Hiring Manager"),
        ("client@kyconnect.demo", "End Client"),
        ("admin@kyconnect.demo", "Platform Admin"),
    ]
    for email, role in roles:
        r = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "Password123!", "role": role},
        )
        assert r.status_code == 200, f"{role}: {r.text}"


def test_login_rejects_role_not_on_membership(client):
    """Selecting a different workspace role must not mint a new membership."""
    r = client.post(
        "/api/v1/auth/login",
        json={
            "email": "seeker@kyconnect.demo",
            "password": "Password123!",
            "role": "Platform Admin",
        },
    )
    assert r.status_code == 403, r.text
    assert "membership" in r.json()["detail"].lower()
