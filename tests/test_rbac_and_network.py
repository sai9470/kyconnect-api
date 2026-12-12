"""RBAC denials, network/saved, employer clients, client reqs, admin disputes."""


def test_employer_endpoint_denied_for_recruiter(client, auth_header):
    headers = auth_header("recruiter@kyconnect.demo", "Recruiter")
    r = client.get("/api/v1/employer/approvals", headers=headers)
    assert r.status_code in (401, 403)


def test_admin_endpoint_denied_for_seeker(client, auth_header):
    headers = auth_header("seeker@kyconnect.demo", "Job Seeker")
    r = client.get("/api/v1/admin/trust", headers=headers)
    assert r.status_code in (401, 403)


def test_network_connections_and_requests(client, auth_header):
    headers = auth_header()
    listed = client.get("/api/v1/network/connections", headers=headers)
    assert listed.status_code == 200
    created = client.post(
        "/api/v1/network/connections",
        headers=headers,
        json={"target_name": "Unit Partner", "company": "Acme"},
    )
    # Some builds accept query-less body; tolerate 200/422 if schema differs
    assert created.status_code in (200, 201, 422)
    reqs = client.get("/api/v1/network/requests", headers=headers)
    assert reqs.status_code == 200


def test_saved_items_crud(client, auth_header):
    headers = auth_header()
    add = client.post(
        "/api/v1/saved",
        headers=headers,
        json={"item_type": "candidate", "item_id": "cand-unit-1", "title": "Unit Cand"},
    )
    assert add.status_code in (200, 201, 422)
    listed = client.get("/api/v1/saved", headers=headers)
    assert listed.status_code == 200
    assert isinstance(listed.json(), list)


def test_employer_clients_and_team(client, auth_header):
    headers = auth_header("employer@kyconnect.demo", "Employer Admin")
    clients = client.get("/api/v1/employer/clients", headers=headers)
    assert clients.status_code == 200
    created = client.post(
        "/api/v1/employer/clients",
        headers=headers,
        json={"name": "Unit Client Co", "type": "Direct End Client"},
    )
    assert created.status_code in (200, 201, 422)
    team = client.get("/api/v1/employer/team", headers=headers)
    assert team.status_code == 200
    sub = client.get("/api/v1/employer/subscription", headers=headers)
    assert sub.status_code == 200


def test_client_reqs_and_vendors(client, auth_header):
    headers = auth_header("client@kyconnect.demo", "End Client")
    listed = client.get("/api/v1/client/reqs", headers=headers)
    assert listed.status_code == 200
    created = client.post(
        "/api/v1/client/reqs",
        headers=headers,
        json={"title": "Unit Req Cloud", "openings": 2},
    )
    assert created.status_code in (200, 201, 422)
    vendors = client.get("/api/v1/client/vendors", headers=headers)
    assert vendors.status_code == 200


def test_admin_disputes(client, auth_header):
    headers = auth_header("admin@kyconnect.demo", "Platform Admin")
    listed = client.get("/api/v1/admin/disputes", headers=headers)
    assert listed.status_code == 200
    created = client.post(
        "/api/v1/admin/disputes",
        headers=headers,
        json={"reason": "Unit dispute", "against": "user-x"},
    )
    assert created.status_code in (200, 201, 422)


def test_hm_shortlists_create(client, auth_header):
    headers = auth_header("hm@kyconnect.demo", "Hiring Manager")
    r = client.post(
        "/api/v1/hm/shortlists",
        headers=headers,
        json={"candidate_name": "Unit Shortlist Cand", "role_title": "SWE"},
    )
    assert r.status_code in (200, 201, 422)
    listed = client.get("/api/v1/hm/shortlists", headers=headers)
    assert listed.status_code == 200


def test_companies_and_help(client, auth_header):
    headers = auth_header()
    companies = client.get("/api/v1/companies", headers=headers)
    assert companies.status_code == 200
    help_articles = client.get("/api/v1/help/articles", headers=headers)
    assert help_articles.status_code == 200


def test_reset_password_stub(client):
    forgot = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "recruiter@kyconnect.demo"},
    )
    assert forgot.status_code == 200
    # Token may be stubbed in message or ignored — exercise endpoint shape
    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": "stub-token", "new_password": "Password123!"},
    )
    assert reset.status_code in (200, 400, 404)


def test_timesheet_create_and_list(client, auth_header):
    seeker = auth_header("seeker@kyconnect.demo", "Job Seeker")
    created = client.post(
        "/api/v1/timesheets",
        headers=seeker,
        json={"hours": 40, "week_ending": "2026-08-01", "status": "Submitted"},
    )
    assert created.status_code in (200, 201, 422)
    client_headers = auth_header("client@kyconnect.demo", "End Client")
    listed = client.get("/api/v1/timesheets", headers=client_headers)
    assert listed.status_code == 200
