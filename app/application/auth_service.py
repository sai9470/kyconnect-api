from __future__ import annotations

from datetime import timedelta
from hashlib import sha256

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
)
from app.infrastructure.db import models
from app.infrastructure.db.base import utcnow
from app.infrastructure.integrations.stubs import email_port, linkedin_port

ROLES = {
    "Recruiter",
    "Bench Sales",
    "Job Seeker",
    "Employer Admin",
    "Hiring Manager",
    "End Client",
    "Platform Admin",
}


def _initials(name: str) -> str:
    parts = [p for p in name.split() if p]
    if not parts:
        return "U"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _primary_membership(db: Session, user_id: str) -> models.Membership | None:
    return (
        db.query(models.Membership)
        .filter(models.Membership.user_id == user_id, models.Membership.status == "active")
        .order_by(models.Membership.created_at.asc())
        .first()
    )


def user_payload(db: Session, user: models.User, role: str | None = None) -> dict:
    m = _primary_membership(db, user.id)
    org = db.get(models.Organization, m.organization_id) if m else None
    profile = user.profile
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": role or (m.role if m else "Recruiter"),
        "organization_id": m.organization_id if m else None,
        "organization_name": org.name if org else None,
        "seeker_signup_type": profile.seeker_signup_type if profile else None,
    }


def register(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str,
    role: str,
    company_name: str | None,
    seeker_signup_type: str | None,
) -> dict:
    if role not in ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {sorted(ROLES)}")
    if role == "End Client":
        raise HTTPException(
            status_code=400,
            detail="End Client cannot self-signup; use login after invite/role switch.",
        )
    existing = db.query(models.User).filter(models.User.email == email.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = models.User(
        email=email.lower(),
        password_hash=hash_password(password),
        full_name=full_name,
        initials=_initials(full_name),
        email_verified=False,
    )
    db.add(user)
    db.flush()

    org = models.Organization(
        name=company_name or f"{full_name}'s Workspace",
        org_type="employer" if role in {"Employer Admin", "Hiring Manager"} else "staffing",
        logo_text=_initials(company_name or full_name),
        verification_status="pending",
    )
    db.add(org)
    db.flush()

    db.add(
        models.Membership(
            organization_id=org.id,
            user_id=user.id,
            role=role,
            is_admin=role in {"Employer Admin", "Platform Admin"},
        )
    )
    db.add(
        models.UserProfile(
            user_id=user.id,
            display_role=role,
            company_name=company_name,
            seeker_signup_type=seeker_signup_type if role == "Job Seeker" else None,
        )
    )
    if role == "Employer Admin":
        db.add(models.Subscription(organization_id=org.id, plan_name="Starter", seats=5))
    if role == "Job Seeker":
        for key, title in [
            ("onboard-profile", "Profile & Resume Onboarding Assessment"),
            ("skills-core", "Core Skills Assessment"),
        ]:
            db.add(
                models.AssessmentAttempt(
                    user_id=user.id,
                    template_key=key,
                    title=title,
                    status="pending",
                )
            )
    db.commit()
    db.refresh(user)
    return issue_tokens(db, user, role)


def login(db: Session, *, email: str, password: str, role: str) -> dict:
    if role not in ROLES:
        raise HTTPException(status_code=400, detail="Invalid role")
    user = db.query(models.User).filter(models.User.email == email.lower()).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    membership = (
        db.query(models.Membership)
        .filter(
            models.Membership.user_id == user.id,
            models.Membership.role == role,
            models.Membership.status == "active",
        )
        .first()
    )
    if not membership:
        # Do not auto-create roles at login — that was privilege escalation
        # (any demo user could pick Platform Admin and get a new membership).
        primary = _primary_membership(db, user.id)
        if not primary:
            raise HTTPException(status_code=403, detail="No workspace membership")
        raise HTTPException(
            status_code=403,
            detail=(
                f"No active '{role}' membership for this account. "
                f"Signed workspace role is '{primary.role}'."
            ),
        )
    user.last_login_at = utcnow()
    db.commit()
    return issue_tokens(db, user, role)


def issue_tokens(db: Session, user: models.User, role: str) -> dict:
    access = create_access_token(user.id, role)
    refresh = create_refresh_token(user.id)
    db.add(
        models.AuthSession(
            user_id=user.id,
            refresh_token_hash=sha256(refresh.encode()).hexdigest(),
            expires_at=utcnow() + timedelta(days=14),
        )
    )
    db.commit()
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "role": role,
        "user": user_payload(db, user, role),
    }


def forgot_password(db: Session, email: str) -> dict:
    user = db.query(models.User).filter(models.User.email == email.lower()).first()
    # Always return ok to avoid enumeration
    if not user:
        return {"message": "If the account exists, a reset email was sent.", "detail": None}
    raw = create_refresh_token(user.id)
    token_hash = sha256(raw.encode()).hexdigest()
    db.add(
        models.PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=utcnow() + timedelta(hours=2),
        )
    )
    db.commit()
    result = email_port.send(
        user.email,
        "KyConnect password reset",
        f"Reset token (dev stub): {raw}",
    )
    return {
        "message": "If the account exists, a reset email was sent.",
        "detail": {"email_stub": result.message, "dev_token": raw if result.disabled else None},
    }


def reset_password(db: Session, token: str, new_password: str) -> dict:
    token_hash = sha256(token.encode()).hexdigest()
    row = (
        db.query(models.PasswordResetToken)
        .filter(
            models.PasswordResetToken.token_hash == token_hash,
            models.PasswordResetToken.used_at.is_(None),
        )
        .first()
    )
    if not row or row.expires_at < utcnow():
        raise HTTPException(status_code=400, detail="Invalid or expired token")
    user = db.get(models.User, row.user_id)
    if not user:
        raise HTTPException(status_code=400, detail="Invalid token")
    user.password_hash = hash_password(new_password)
    row.used_at = utcnow()
    db.commit()
    return {"message": "Password updated"}


def linkedin_start(state: str) -> dict:
    result = linkedin_port.authorize_url(state)
    if result.disabled and not result.ok:
        raise HTTPException(status_code=501, detail=result.message)
    return {"authorize_url": result.data.get("authorize_url") if result.data else None, "stub": result.disabled}


def linkedin_callback(db: Session, code: str, role: str) -> dict:
    result = linkedin_port.exchange_code(code)
    if result.disabled:
        # Dev stub login surface
        email = f"linkedin.{role.replace(' ', '').lower()}@example.com"
        user = db.query(models.User).filter(models.User.email == email).first()
        if not user:
            return register(
                db,
                email=email,
                password="linkedin-stub-pass",
                full_name="LinkedIn Stub User",
                role=role if role != "End Client" else "Recruiter",
                company_name="LinkedIn Stub Co",
                seeker_signup_type="own",
            )
        return login(db, email=email, password="linkedin-stub-pass", role=role)
    raise HTTPException(status_code=501, detail="LinkedIn OAuth not configured")
