from __future__ import annotations

from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, require_roles
from app.api.v1 import schemas
from app.application import auth_service
from app.core.config import get_settings
from app.infrastructure.db import models
from app.infrastructure.integrations.stubs import (
    idv_port,
    payments_port,
    realtime_port,
    storage_port,
)

api = APIRouter()

EmployerUser = Annotated[models.User, Depends(require_roles("Employer Admin"))]
HmUser = Annotated[models.User, Depends(require_roles("Hiring Manager"))]
ClientUser = Annotated[models.User, Depends(require_roles("End Client"))]
AdminUser = Annotated[models.User, Depends(require_roles("Platform Admin"))]


# ── Health / integrations ─────────────────────────────────────────────
@api.get("/health")
def health():
    return {"status": "ok", "service": get_settings().app_name}


@api.get("/integrations/status", response_model=schemas.IntegrationStatusOut)
def integrations_status():
    s = get_settings()
    return schemas.IntegrationStatusOut(
        email=s.email_provider,
        linkedin_oauth=s.linkedin_oauth_enabled,
        s3=s.s3_enabled,
        stripe=s.stripe_enabled,
        idv=s.idv_enabled,
        realtime_chat=s.realtime_chat_enabled,
    )


# ── Auth ───────────────────────────────────────────────────────────────
@api.post("/auth/register", response_model=schemas.TokenResponse)
def register(body: schemas.RegisterRequest, db: DbSession):
    return auth_service.register(
        db,
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        role=body.role,
        company_name=body.company_name,
        seeker_signup_type=body.seeker_signup_type,
    )


@api.post("/auth/login", response_model=schemas.TokenResponse)
def login(body: schemas.LoginRequest, db: DbSession):
    return auth_service.login(db, email=body.email, password=body.password, role=body.role)


@api.get("/auth/me", response_model=schemas.UserOut)
def me(user: CurrentUser, db: DbSession):
    m = (
        db.query(models.Membership)
        .filter(models.Membership.user_id == user.id, models.Membership.status == "active")
        .first()
    )
    return auth_service.user_payload(db, user, m.role if m else "Recruiter")


@api.post("/auth/forgot-password", response_model=schemas.OkMessage)
def forgot_password(body: schemas.ForgotPasswordRequest, db: DbSession):
    return auth_service.forgot_password(db, body.email)


@api.post("/auth/reset-password", response_model=schemas.OkMessage)
def reset_password(body: schemas.ResetPasswordRequest, db: DbSession):
    return auth_service.reset_password(db, body.token, body.new_password)


@api.get("/auth/oauth/linkedin/start")
def linkedin_start(state: str = "kyconnect"):
    return auth_service.linkedin_start(state)


@api.post("/auth/oauth/linkedin/callback", response_model=schemas.TokenResponse)
def linkedin_callback(db: DbSession, code: str = "stub", role: str = "Recruiter"):
    return auth_service.linkedin_callback(db, code, role)


# ── Public ─────────────────────────────────────────────────────────────
@api.get("/public/jobs", response_model=List[schemas.JobOut])
def public_jobs(db: DbSession, q: Optional[str] = None):
    query = db.query(models.Job).filter(models.Job.is_public.is_(True), models.Job.status == "Active")
    if q:
        like = f"%{q}%"
        query = query.filter(models.Job.title.ilike(like))
    rows = query.order_by(models.Job.created_at.desc()).limit(50).all()
    return [_job_out(j) for j in rows]


@api.get("/public/talent", response_model=List[schemas.CandidateOut])
def public_talent(db: DbSession, q: Optional[str] = None):
    query = db.query(models.Candidate).filter(models.Candidate.is_hotlisted.is_(True))
    if q:
        like = f"%{q}%"
        query = query.filter(models.Candidate.job_title.ilike(like))
    rows = query.order_by(models.Candidate.created_at.desc()).limit(50).all()
    return [_candidate_out(c) for c in rows]


# ── Candidates / hotlist ───────────────────────────────────────────────
@api.get("/candidates", response_model=List[schemas.CandidateOut])
def list_candidates(
    user: CurrentUser,
    db: DbSession,
    hotlisted: Optional[bool] = None,
    q: Optional[str] = None,
):
    query = db.query(models.Candidate)
    if hotlisted is not None:
        query = query.filter(models.Candidate.is_hotlisted.is_(hotlisted))
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(models.Candidate.full_name.ilike(like), models.Candidate.job_title.ilike(like))
        )
    return [_candidate_out(c) for c in query.order_by(models.Candidate.created_at.desc()).limit(100).all()]


@api.post("/candidates", response_model=schemas.CandidateOut)
def create_candidate(body: schemas.CandidateIn, user: CurrentUser, db: DbSession):
    org_id = _org_id(db, user.id)
    row = models.Candidate(
        organization_id=org_id,
        full_name=body.full_name,
        job_title=body.job_title,
        email=body.email,
        location=body.location,
        visa_status=body.visa_status,
        experience_years=body.experience_years,
        education=body.education,
        skills_csv=",".join(body.skills),
        is_hotlisted=body.is_hotlisted,
        notes=body.notes,
        posted_by_user_id=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    _notify(db, user.id, "candidate", f"Candidate {row.full_name} created")
    return _candidate_out(row)


@api.post("/candidates/onboard", response_model=schemas.ApprovalOut)
def onboard_candidate(body: schemas.CandidateIn, user: CurrentUser, db: DbSession):
    org_id = _org_id(db, user.id)
    cand = models.Candidate(
        organization_id=org_id,
        full_name=body.full_name,
        job_title=body.job_title,
        email=body.email,
        location=body.location,
        visa_status=body.visa_status,
        experience_years=body.experience_years,
        education=body.education,
        skills_csv=",".join(body.skills),
        is_hotlisted=False,
        posted_by_user_id=user.id,
    )
    db.add(cand)
    db.flush()
    approval = models.CandidateApproval(
        organization_id=org_id or cand.id,
        candidate_name=body.full_name,
        job_title=body.job_title,
        status="Pending",
        source="bench-onboard",
        requested_by_user_id=user.id,
    )
    db.add(approval)
    db.commit()
    db.refresh(approval)
    return schemas.ApprovalOut(
        id=approval.id,
        candidate_name=approval.candidate_name,
        job_title=approval.job_title,
        status=approval.status,
        source=approval.source,
    )


@api.get("/candidates/{candidate_id}", response_model=schemas.CandidateOut)
def get_candidate(candidate_id: str, user: CurrentUser, db: DbSession):
    row = db.get(models.Candidate, candidate_id)
    if not row:
        raise HTTPException(404, "Candidate not found")
    return _candidate_out(row)


@api.patch("/candidates/{candidate_id}", response_model=schemas.CandidateOut)
def update_candidate(candidate_id: str, body: schemas.CandidateIn, user: CurrentUser, db: DbSession):
    row = db.get(models.Candidate, candidate_id)
    if not row:
        raise HTTPException(404, "Candidate not found")
    row.full_name = body.full_name
    row.job_title = body.job_title
    row.email = body.email
    row.location = body.location
    row.visa_status = body.visa_status
    row.experience_years = body.experience_years
    row.education = body.education
    row.skills_csv = ",".join(body.skills)
    row.is_hotlisted = body.is_hotlisted
    row.notes = body.notes
    db.commit()
    db.refresh(row)
    return _candidate_out(row)


# ── Jobs ───────────────────────────────────────────────────────────────
@api.get("/jobs", response_model=List[schemas.JobOut])
def list_jobs(user: CurrentUser, db: DbSession, q: Optional[str] = None):
    query = db.query(models.Job)
    if q:
        query = query.filter(models.Job.title.ilike(f"%{q}%"))
    return [_job_out(j) for j in query.order_by(models.Job.created_at.desc()).limit(100).all()]


@api.get("/jobs/search", response_model=List[schemas.JobOut])
def search_jobs(user: CurrentUser, db: DbSession, q: Optional[str] = None):
    return list_jobs(user, db, q)


@api.post("/jobs", response_model=schemas.JobOut)
def create_job(body: schemas.JobIn, user: CurrentUser, db: DbSession):
    row = models.Job(
        organization_id=_org_id(db, user.id),
        title=body.title,
        location=body.location,
        employment_type=body.employment_type,
        min_rate=body.min_rate,
        max_rate=body.max_rate,
        currency=body.currency,
        description=body.description,
        visa_notes=body.visa_notes,
        is_public=body.is_public,
        status=body.status,
        created_by_user_id=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    _notify(db, user.id, "job", f"Job {row.title} published")
    return _job_out(row)


@api.patch("/jobs/{job_id}", response_model=schemas.JobOut)
def update_job(job_id: str, body: schemas.JobIn, user: CurrentUser, db: DbSession):
    row = db.get(models.Job, job_id)
    if not row:
        raise HTTPException(404, "Job not found")
    for field, value in body.model_dump().items():
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return _job_out(row)


@api.post("/jobs/{job_id}/applicants")
def apply_to_job(job_id: str, user: CurrentUser, db: DbSession):
    job = db.get(models.Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    existing = (
        db.query(models.JobApplicant)
        .filter(models.JobApplicant.job_id == job_id, models.JobApplicant.seeker_user_id == user.id)
        .first()
    )
    if existing:
        return {"id": existing.id, "stage": existing.stage, "message": "Already applied"}
    row = models.JobApplicant(job_id=job_id, seeker_user_id=user.id)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "stage": row.stage, "message": "Applied"}


@api.get("/jobs/applications/mine")
def my_applications(user: CurrentUser, db: DbSession):
    rows = db.query(models.JobApplicant).filter(models.JobApplicant.seeker_user_id == user.id).all()
    return [{"id": r.id, "job_id": r.job_id, "stage": r.stage, "seeker_status": r.seeker_status} for r in rows]


@api.get("/jobs/{job_id}/applicants")
def job_applicants(job_id: str, user: CurrentUser, db: DbSession):
    rows = db.query(models.JobApplicant).filter(models.JobApplicant.job_id == job_id).all()
    return [{"id": r.id, "seeker_user_id": r.seeker_user_id, "stage": r.stage} for r in rows]


# ── Submittals ─────────────────────────────────────────────────────────
@api.get("/submittals", response_model=List[schemas.SubmittalOut])
def list_submittals(user: CurrentUser, db: DbSession):
    rows = db.query(models.Submittal).order_by(models.Submittal.created_at.desc()).limit(100).all()
    return [
        schemas.SubmittalOut(
            id=r.id,
            job_id=r.job_id,
            candidate_id=r.candidate_id,
            stage=r.stage,
            status=r.status,
            bill_rate=r.bill_rate,
            pay_rate=r.pay_rate,
            notes=r.notes,
        )
        for r in rows
    ]


@api.post("/submittals", response_model=schemas.SubmittalOut)
def create_submittal(body: schemas.SubmittalIn, user: CurrentUser, db: DbSession):
    row = models.Submittal(
        job_id=body.job_id,
        candidate_id=body.candidate_id,
        submitted_by_user_id=user.id,
        bill_rate=body.bill_rate,
        pay_rate=body.pay_rate,
        notes=body.notes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return schemas.SubmittalOut(
        id=row.id,
        job_id=row.job_id,
        candidate_id=row.candidate_id,
        stage=row.stage,
        status=row.status,
        bill_rate=row.bill_rate,
        pay_rate=row.pay_rate,
        notes=row.notes,
    )


@api.patch("/submittals/{submittal_id}", response_model=schemas.SubmittalOut)
def update_submittal(submittal_id: str, stage: str, user: CurrentUser, db: DbSession):
    row = db.get(models.Submittal, submittal_id)
    if not row:
        raise HTTPException(404, "Submittal not found")
    row.stage = stage
    db.commit()
    db.refresh(row)
    return schemas.SubmittalOut(
        id=row.id,
        job_id=row.job_id,
        candidate_id=row.candidate_id,
        stage=row.stage,
        status=row.status,
        bill_rate=row.bill_rate,
        pay_rate=row.pay_rate,
        notes=row.notes,
    )


# ── Network / saves ────────────────────────────────────────────────────
@api.get("/network/connections")
def list_connections(user: CurrentUser, db: DbSession):
    rows = (
        db.query(models.Connection)
        .filter(
            (models.Connection.requester_user_id == user.id)
            | (models.Connection.addressee_user_id == user.id)
        )
        .all()
    )
    return [
        {
            "id": r.id,
            "requester_user_id": r.requester_user_id,
            "addressee_user_id": r.addressee_user_id,
            "status": r.status,
        }
        for r in rows
    ]


@api.post("/network/connections")
def request_connection(user: CurrentUser, db: DbSession, addressee_user_id: str):
    row = models.Connection(requester_user_id=user.id, addressee_user_id=addressee_user_id)
    db.add(row)
    db.commit()
    return {"id": row.id, "status": row.status}


@api.get("/network/requests")
def partner_requests(user: CurrentUser, db: DbSession):
    rows = db.query(models.PartnerRequest).filter(models.PartnerRequest.from_user_id == user.id).all()
    return [
        {"id": r.id, "message": r.message, "status": r.status, "to_org_id": r.to_org_id}
        for r in rows
    ]


@api.post("/network/requests")
def create_partner_request(user: CurrentUser, db: DbSession, message: str = "", to_org_id: Optional[str] = None):
    row = models.PartnerRequest(
        from_user_id=user.id,
        from_org_id=_org_id(db, user.id),
        to_org_id=to_org_id,
        message=message,
    )
    db.add(row)
    db.commit()
    return {"id": row.id, "status": row.status}


@api.get("/saved")
def list_saved(user: CurrentUser, db: DbSession):
    rows = db.query(models.SavedItem).filter(models.SavedItem.user_id == user.id).all()
    return [{"id": r.id, "item_type": r.item_type, "item_id": r.item_id} for r in rows]


@api.post("/saved")
def save_item(user: CurrentUser, db: DbSession, item_type: str, item_id: str):
    row = models.SavedItem(user_id=user.id, item_type=item_type, item_id=item_id)
    db.add(row)
    db.commit()
    return {"id": row.id}


@api.delete("/saved/{saved_id}")
def unsave_item(saved_id: str, user: CurrentUser, db: DbSession):
    row = db.get(models.SavedItem, saved_id)
    if row and row.user_id == user.id:
        db.delete(row)
        db.commit()
    return {"message": "ok"}


@api.get("/companies")
def list_companies(user: CurrentUser, db: DbSession):
    rows = db.query(models.Organization).limit(100).all()
    return [
        {
            "id": o.id,
            "name": o.name,
            "org_type": o.org_type,
            "location": o.location,
            "verification_status": o.verification_status,
            "logo_text": o.logo_text,
        }
        for o in rows
    ]


# ── Chats ──────────────────────────────────────────────────────────────
@api.get("/chats/threads", response_model=List[schemas.ThreadOut])
def list_threads(user: CurrentUser, db: DbSession):
    rows = db.query(models.ChatThread).order_by(models.ChatThread.created_at.desc()).limit(50).all()
    return [
        schemas.ThreadOut(id=t.id, subject=t.subject, status=t.status, job_id=t.job_id, candidate_id=t.candidate_id)
        for t in rows
    ]


@api.post("/chats/threads", response_model=schemas.ThreadOut)
def create_thread(
    user: CurrentUser,
    db: DbSession,
    subject: str = "Conversation",
    job_id: Optional[str] = None,
    candidate_id: Optional[str] = None,
):
    t = models.ChatThread(subject=subject, job_id=job_id, candidate_id=candidate_id)
    db.add(t)
    db.commit()
    db.refresh(t)
    realtime_port.publish(f"thread:{t.id}", "created", {"id": t.id})
    return schemas.ThreadOut(id=t.id, subject=t.subject, status=t.status, job_id=t.job_id, candidate_id=t.candidate_id)


@api.get("/chats/threads/{thread_id}/messages", response_model=List[schemas.MessageOut])
def list_messages(thread_id: str, user: CurrentUser, db: DbSession):
    rows = (
        db.query(models.ChatMessage)
        .filter(models.ChatMessage.chat_thread_id == thread_id)
        .order_by(models.ChatMessage.created_at.asc())
        .all()
    )
    return [
        schemas.MessageOut(
            id=m.id,
            chat_thread_id=m.chat_thread_id,
            sender_user_id=m.sender_user_id,
            text=m.text,
            created_at=m.created_at,
        )
        for m in rows
    ]


@api.post("/chats/threads/{thread_id}/messages", response_model=schemas.MessageOut)
def send_message(thread_id: str, body: schemas.MessageIn, user: CurrentUser, db: DbSession):
    if not db.get(models.ChatThread, thread_id):
        raise HTTPException(404, "Thread not found")
    m = models.ChatMessage(chat_thread_id=thread_id, sender_user_id=user.id, text=body.text)
    db.add(m)
    db.commit()
    db.refresh(m)
    realtime_port.publish(f"thread:{thread_id}", "message", {"id": m.id, "text": m.text})
    return schemas.MessageOut(
        id=m.id,
        chat_thread_id=m.chat_thread_id,
        sender_user_id=m.sender_user_id,
        text=m.text,
        created_at=m.created_at,
    )


# ── Notifications / docs / settings / analytics ────────────────────────
@api.get("/notifications", response_model=List[schemas.NotificationOut])
def list_notifications(user: CurrentUser, db: DbSession):
    rows = (
        db.query(models.Notification)
        .filter(models.Notification.user_id == user.id)
        .order_by(models.Notification.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        schemas.NotificationOut(
            id=n.id, kind=n.kind, title=n.title, body=n.body, unread=n.unread, created_at=n.created_at
        )
        for n in rows
    ]


@api.post("/notifications/read-all")
def read_all_notifications(user: CurrentUser, db: DbSession):
    db.query(models.Notification).filter(
        models.Notification.user_id == user.id, models.Notification.unread.is_(True)
    ).update({"unread": False})
    db.commit()
    return {"message": "ok"}


@api.get("/documents", response_model=List[schemas.DocumentOut])
def list_documents(user: CurrentUser, db: DbSession):
    rows = db.query(models.Document).order_by(models.Document.created_at.desc()).limit(100).all()
    return [
        schemas.DocumentOut(
            id=d.id, doc_type=d.doc_type, status=d.status, file_name=d.file_name, storage_url=d.storage_url
        )
        for d in rows
    ]


@api.post("/documents", response_model=schemas.DocumentOut)
async def upload_document(
    user: CurrentUser,
    db: DbSession,
    doc_type: str = "resume",
    file: UploadFile = File(...),
):
    content = await file.read()
    result = storage_port.upload(f"docs/{user.id}/{file.filename}", content, file.content_type or "application/octet-stream")
    url = (result.data or {}).get("url")
    row = models.Document(
        organization_id=_org_id(db, user.id),
        owner_user_id=user.id,
        doc_type=doc_type,
        status="uploaded",
        storage_url=url,
        file_name=file.filename,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return schemas.DocumentOut(
        id=row.id, doc_type=row.doc_type, status=row.status, file_name=row.file_name, storage_url=row.storage_url
    )


@api.get("/documents/{doc_id}")
def get_document(doc_id: str, user: CurrentUser, db: DbSession):
    row = db.get(models.Document, doc_id)
    if not row:
        raise HTTPException(404, "Not found")
    signed = storage_port.signed_url(row.storage_url or doc_id)
    return {
        "id": row.id,
        "file_name": row.file_name,
        "url": (signed.data or {}).get("url") or row.storage_url,
        "stub": signed.disabled,
    }


@api.get("/settings")
def get_settings_api(user: CurrentUser, db: DbSession):
    org_id = _org_id(db, user.id) or "personal"
    row = db.get(models.WorkspaceSetting, org_id)
    return {
        "organization_id": org_id,
        "notification_prefs": row.notification_prefs if row else "{}",
        "theme_preference": user.profile.theme_preference if user.profile else "light",
        "profile": {
            "full_name": user.full_name,
            "email": user.email,
            "bio": user.profile.bio if user.profile else None,
            "phone": user.profile.phone if user.profile else None,
        },
    }


@api.patch("/settings")
def patch_settings(user: CurrentUser, db: DbSession, notification_prefs: Optional[str] = None, theme: Optional[str] = None):
    org_id = _org_id(db, user.id) or "personal"
    row = db.get(models.WorkspaceSetting, org_id)
    if not row:
        row = models.WorkspaceSetting(organization_id=org_id)
        db.add(row)
    if notification_prefs is not None:
        row.notification_prefs = notification_prefs
    if theme and user.profile:
        user.profile.theme_preference = theme
    db.commit()
    return {"message": "ok"}


@api.patch("/users/me")
def patch_me(
    user: CurrentUser,
    db: DbSession,
    full_name: Optional[str] = None,
    phone: Optional[str] = None,
    bio: Optional[str] = None,
    hotlist_visibility: Optional[str] = None,
):
    if full_name:
        user.full_name = full_name
    if user.profile:
        if phone is not None:
            user.profile.phone = phone
        if bio is not None:
            user.profile.bio = bio
        if hotlist_visibility is not None:
            user.profile.hotlist_visibility = hotlist_visibility
    db.commit()
    return auth_service.user_payload(db, user)


@api.get("/analytics/overview", response_model=schemas.AnalyticsOut)
def analytics(user: CurrentUser, db: DbSession):
    return schemas.AnalyticsOut(
        jobs_active=db.query(models.Job).filter(models.Job.status == "Active").count(),
        candidates_hotlisted=db.query(models.Candidate).filter(models.Candidate.is_hotlisted.is_(True)).count(),
        submittals_open=db.query(models.Submittal).filter(models.Submittal.status == "open").count(),
        notifications_unread=db.query(models.Notification)
        .filter(models.Notification.user_id == user.id, models.Notification.unread.is_(True))
        .count(),
        extras={"role_hint": "ok"},
    )


@api.get("/help/articles")
def help_articles():
    return [
        {"id": "1", "slug": "getting-started", "title": "Getting started with KyConnect", "body": "Create your workspace and invite your team."},
        {"id": "2", "slug": "hotlist", "title": "Publishing a hotlist", "body": "Mark candidates hotlisted to appear on the feed."},
        {"id": "3", "slug": "submittals", "title": "Managing submittals", "body": "Move candidates through pipeline stages."},
    ]


# ── Seeker assessments / placement / timesheets ────────────────────────
@api.get("/assessments/mine", response_model=List[schemas.AssessmentOut])
def my_assessments(user: CurrentUser, db: DbSession):
    rows = db.query(models.AssessmentAttempt).filter(models.AssessmentAttempt.user_id == user.id).all()
    return [
        schemas.AssessmentOut(
            id=r.id, template_key=r.template_key, title=r.title, status=r.status, score=r.score, attempts=r.attempts
        )
        for r in rows
    ]


@api.post("/assessments/{attempt_id}/start", response_model=schemas.AssessmentOut)
def start_assessment(attempt_id: str, user: CurrentUser, db: DbSession):
    row = db.get(models.AssessmentAttempt, attempt_id)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Not found")
    row.status = "in_progress"
    row.attempts += 1
    db.commit()
    db.refresh(row)
    return schemas.AssessmentOut(
        id=row.id, template_key=row.template_key, title=row.title, status=row.status, score=row.score, attempts=row.attempts
    )


@api.post("/assessments/{attempt_id}/submit", response_model=schemas.AssessmentOut)
def submit_assessment(attempt_id: str, user: CurrentUser, db: DbSession, score: float = 85):
    row = db.get(models.AssessmentAttempt, attempt_id)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Not found")
    row.score = score
    row.status = "passed" if score >= 70 else "failed"
    db.commit()
    db.refresh(row)
    return schemas.AssessmentOut(
        id=row.id, template_key=row.template_key, title=row.title, status=row.status, score=row.score, attempts=row.attempts
    )


@api.post("/timesheets")
def submit_timesheet(user: CurrentUser, db: DbSession, hours: float, week_ending: Optional[str] = None):
    row = models.Timesheet(user_id=user.id, hours=hours, week_ending=week_ending, status="Submitted")
    db.add(row)
    db.commit()
    return {"id": row.id, "status": row.status, "hours": row.hours}


@api.get("/timesheets")
def list_timesheets(user: CurrentUser, db: DbSession):
    rows = db.query(models.Timesheet).order_by(models.Timesheet.created_at.desc()).limit(50).all()
    return [{"id": r.id, "user_id": r.user_id, "hours": r.hours, "status": r.status, "week_ending": r.week_ending} for r in rows]


@api.patch("/timesheets/{timesheet_id}")
def approve_timesheet(timesheet_id: str, user: CurrentUser, db: DbSession, status_value: str = "Approved"):
    row = db.get(models.Timesheet, timesheet_id)
    if not row:
        raise HTTPException(404, "Not found")
    row.status = status_value
    db.commit()
    return {"id": row.id, "status": row.status}


# ── Employer / HM / Client / Platform ──────────────────────────────────
@api.get("/employer/approvals", response_model=List[schemas.ApprovalOut])
def employer_approvals(user: EmployerUser, db: DbSession):
    rows = db.query(models.CandidateApproval).order_by(models.CandidateApproval.created_at.desc()).all()
    return [
        schemas.ApprovalOut(
            id=r.id, candidate_name=r.candidate_name, job_title=r.job_title, status=r.status, source=r.source
        )
        for r in rows
    ]


@api.patch("/employer/approvals/{approval_id}")
def decide_approval(approval_id: str, user: EmployerUser, db: DbSession, status_value: str = "Approved"):
    row = db.get(models.CandidateApproval, approval_id)
    if not row:
        raise HTTPException(404, "Not found")
    row.status = status_value
    if status_value == "Approved":
        cand = (
            db.query(models.Candidate)
            .filter(models.Candidate.full_name == row.candidate_name)
            .order_by(models.Candidate.created_at.desc())
            .first()
        )
        if cand:
            cand.is_hotlisted = True
    db.commit()
    return {"id": row.id, "status": row.status}


@api.get("/employer/clients")
def employer_clients(user: EmployerUser, db: DbSession):
    org_id = _org_id(db, user.id)
    rows = db.query(models.ClientAccount).filter(models.ClientAccount.organization_id == org_id).all()
    return [{"id": r.id, "name": r.name, "industry": r.industry, "status": r.status} for r in rows]


@api.post("/employer/clients")
def create_client(user: EmployerUser, db: DbSession, name: str, industry: Optional[str] = None):
    row = models.ClientAccount(organization_id=_org_id(db, user.id) or "unknown", name=name, industry=industry)
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name}


@api.get("/employer/team")
def employer_team(user: EmployerUser, db: DbSession):
    org_id = _org_id(db, user.id)
    rows = db.query(models.Membership).filter(models.Membership.organization_id == org_id).all()
    out = []
    for m in rows:
        u = db.get(models.User, m.user_id)
        out.append({"membership_id": m.id, "user_id": m.user_id, "role": m.role, "email": u.email if u else None, "full_name": u.full_name if u else None})
    return out


@api.get("/employer/subscription")
def employer_subscription(user: EmployerUser, db: DbSession):
    org_id = _org_id(db, user.id)
    row = db.query(models.Subscription).filter(models.Subscription.organization_id == org_id).first()
    if not row:
        return {"plan_name": "None", "status": "inactive", "seats": 0}
    return {"id": row.id, "plan_name": row.plan_name, "status": row.status, "seats": row.seats}


@api.post("/employer/subscription/checkout")
def subscription_checkout(user: EmployerUser, db: DbSession, plan: str = "Growth"):
    org_id = _org_id(db, user.id) or "unknown"
    result = payments_port.create_checkout(org_id, plan)
    return {"stub": result.disabled, "message": result.message, "data": result.data}


@api.get("/hm/shortlists")
def hm_shortlists(user: HmUser, db: DbSession):
    org_id = _org_id(db, user.id)
    rows = db.query(models.HmShortlist).filter(models.HmShortlist.organization_id == org_id).all()
    return [{"id": r.id, "job_title": r.job_title, "candidate_name": r.candidate_name, "status": r.status} for r in rows]


@api.post("/hm/shortlists")
def create_shortlist(user: HmUser, db: DbSession, job_title: str, candidate_name: str):
    row = models.HmShortlist(
        organization_id=_org_id(db, user.id) or "unknown",
        job_title=job_title,
        candidate_name=candidate_name,
    )
    db.add(row)
    db.commit()
    return {"id": row.id}


@api.get("/hm/scorecards")
def hm_scorecards(user: HmUser, db: DbSession):
    org_id = _org_id(db, user.id)
    rows = db.query(models.Scorecard).filter(models.Scorecard.organization_id == org_id).all()
    return [
        {
            "id": r.id,
            "candidate_name": r.candidate_name,
            "interview_round": r.interview_round,
            "score": r.score,
            "feedback": r.feedback,
            "status": r.status,
        }
        for r in rows
    ]


@api.post("/hm/scorecards")
def create_scorecard(
    user: HmUser,
    db: DbSession,
    candidate_name: str,
    interview_round: str = "R1",
    score: float = 0,
    feedback: str = "",
):
    row = models.Scorecard(
        organization_id=_org_id(db, user.id) or "unknown",
        candidate_name=candidate_name,
        interview_round=interview_round,
        score=score,
        feedback=feedback,
        status="submitted",
    )
    db.add(row)
    db.commit()
    return {"id": row.id, "status": row.status}


@api.get("/client/reqs")
def client_reqs(user: ClientUser, db: DbSession):
    rows = db.query(models.ClientRequisition).all()
    return [{"id": r.id, "title": r.title, "status": r.status, "location": r.location} for r in rows]


@api.post("/client/reqs")
def create_client_req(user: ClientUser, db: DbSession, title: str, location: Optional[str] = None, client_account_id: Optional[str] = None):
    if not client_account_id:
        org_id = _org_id(db, user.id)
        account = db.query(models.ClientAccount).filter(models.ClientAccount.organization_id == org_id).first()
        if not account:
            account = models.ClientAccount(organization_id=org_id or "unknown", name="Default Client")
            db.add(account)
            db.flush()
        client_account_id = account.id
    row = models.ClientRequisition(client_account_id=client_account_id, title=title, location=location)
    db.add(row)
    db.commit()
    return {"id": row.id, "title": row.title}


@api.get("/client/vendors")
def client_vendors(user: ClientUser, db: DbSession):
    rows = db.query(models.Organization).filter(models.Organization.org_type == "staffing").limit(50).all()
    return [{"id": o.id, "name": o.name, "verification_status": o.verification_status} for o in rows]


@api.get("/admin/trust")
def admin_trust(user: AdminUser, db: DbSession):
    rows = db.query(models.TrustRecord).order_by(models.TrustRecord.created_at.desc()).limit(100).all()
    return [{"id": r.id, "kind": r.kind, "status": r.status, "user_id": r.user_id, "organization_id": r.organization_id} for r in rows]


@api.post("/admin/trust/idv")
def start_idv(user: AdminUser, db: DbSession):
    result = idv_port.start_verification(user.id)
    row = models.TrustRecord(user_id=user.id, kind="idv", status="pending")
    db.add(row)
    db.commit()
    return {"trust_id": row.id, "stub": result.disabled, "data": result.data}


@api.get("/admin/disputes")
def admin_disputes(user: AdminUser, db: DbSession):
    rows = db.query(models.ModerationDispute).order_by(models.ModerationDispute.created_at.desc()).all()
    return [{"id": r.id, "title": r.title, "status": r.status, "details": r.details} for r in rows]


@api.post("/admin/disputes")
def create_dispute(user: AdminUser, db: DbSession, title: str, details: str = ""):
    row = models.ModerationDispute(title=title, details=details, reported_by_user_id=user.id)
    db.add(row)
    db.commit()
    return {"id": row.id, "status": row.status}


@api.get("/users/{user_id}/public-profile")
def public_profile(user_id: str, user: CurrentUser, db: DbSession):
    u = db.get(models.User, user_id)
    if not u:
        raise HTTPException(404, "Not found")
    return {
        "id": u.id,
        "full_name": u.full_name,
        "bio": u.profile.bio if u.profile else None,
        "location": u.profile.location if u.profile else None,
        "hotlist_visibility": u.profile.hotlist_visibility if u.profile else None,
    }


# ── helpers ────────────────────────────────────────────────────────────
def _org_id(db: Session, user_id: str) -> Optional[str]:
    m = (
        db.query(models.Membership)
        .filter(models.Membership.user_id == user_id, models.Membership.status == "active")
        .first()
    )
    return m.organization_id if m else None


def _notify(db: Session, user_id: str, kind: str, title: str, body: str = ""):
    db.add(models.Notification(user_id=user_id, kind=kind, title=title, body=body or None))
    db.commit()


def _candidate_out(c: models.Candidate) -> schemas.CandidateOut:
    skills = [s for s in (c.skills_csv or "").split(",") if s]
    return schemas.CandidateOut(
        id=c.id,
        organization_id=c.organization_id,
        full_name=c.full_name,
        job_title=c.job_title,
        email=c.email,
        location=c.location,
        visa_status=c.visa_status,
        experience_years=c.experience_years,
        education=c.education,
        skills=skills,
        is_hotlisted=c.is_hotlisted,
        notes=c.notes,
        created_at=c.created_at,
    )


def _job_out(j: models.Job) -> schemas.JobOut:
    return schemas.JobOut(
        id=j.id,
        organization_id=j.organization_id,
        title=j.title,
        location=j.location,
        employment_type=j.employment_type,
        min_rate=j.min_rate,
        max_rate=j.max_rate,
        currency=j.currency,
        description=j.description,
        visa_notes=j.visa_notes,
        is_public=j.is_public,
        status=j.status,
        created_at=j.created_at,
    )
