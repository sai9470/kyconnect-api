"""Core SQLAlchemy models for KyConnect V1 runtime."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.db.base import Base, SoftIdMixin, TimestampMixin, new_id, utcnow


class Organization(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(255))
    org_type: Mapped[str] = mapped_column(String(64), default="staffing")
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(64), default="pending")
    max_seats: Mapped[int] = mapped_column(Integer, default=15)
    logo_text: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)

    memberships: Mapped[list[Membership]] = relationship(back_populates="organization")
    jobs: Mapped[list[Job]] = relationship(back_populates="organization")
    candidates: Mapped[list[Candidate]] = relationship(back_populates="organization")


class User(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(64), default="active")
    initials: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    memberships: Mapped[list[Membership]] = relationship(back_populates="user")
    profile: Mapped[Optional[UserProfile]] = relationship(back_populates="user", uselist=False)


class Membership(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("organization_id", "user_id", "role", name="uq_membership"),)

    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    role: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(64), default="active")
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    seat_allocated: Mapped[bool] = mapped_column(Boolean, default=True)

    organization: Mapped[Organization] = relationship(back_populates="memberships")
    user: Mapped[User] = relationship(back_populates="memberships")


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    display_role: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    seeker_signup_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    theme_preference: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    hotlist_visibility: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="profile")


class PasswordResetToken(Base, SoftIdMixin):
    __tablename__ = "password_reset_tokens"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    token_hash: Mapped[str] = mapped_column(String(255))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuthSession(Base, SoftIdMixin):
    __tablename__ = "auth_sessions"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    refresh_token_hash: Mapped[str] = mapped_column(String(255))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Candidate(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "candidates"

    organization_id: Mapped[Optional[str]] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    full_name: Mapped[str] = mapped_column(String(255))
    job_title: Mapped[str] = mapped_column(String(255))
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    visa_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    experience_years: Mapped[int] = mapped_column(Integer, default=0)
    education: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    skills_csv: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_hotlisted: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    posted_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)

    organization: Mapped[Optional[Organization]] = relationship(back_populates="candidates")


class Job(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "jobs"

    organization_id: Mapped[Optional[str]] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="Active")
    employment_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    min_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    visa_notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)

    organization: Mapped[Optional[Organization]] = relationship(back_populates="jobs")


class Submittal(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "submittals"

    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"))
    candidate_id: Mapped[str] = mapped_column(ForeignKey("candidates.id"))
    submitted_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)
    stage: Mapped[str] = mapped_column(String(64), default="Submitted")
    status: Mapped[str] = mapped_column(String(64), default="open")
    bill_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pay_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class JobApplicant(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "job_applicants"

    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"))
    seeker_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    stage: Mapped[str] = mapped_column(String(64), default="Applied")
    seeker_status: Mapped[str] = mapped_column(String(64), default="active")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Connection(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "connections"

    requester_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    addressee_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(64), default="Pending")


class PartnerRequest(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "partner_requests"

    from_org_id: Mapped[Optional[str]] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    to_org_id: Mapped[Optional[str]] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    from_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="Pending")


class ChatThread(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "chat_threads"

    job_id: Mapped[Optional[str]] = mapped_column(ForeignKey("jobs.id"), nullable=True)
    candidate_id: Mapped[Optional[str]] = mapped_column(ForeignKey("candidates.id"), nullable=True)
    subject: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="open")


class ChatMessage(Base, SoftIdMixin):
    __tablename__ = "chat_messages"

    chat_thread_id: Mapped[str] = mapped_column(ForeignKey("chat_threads.id"))
    sender_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Notification(Base, SoftIdMixin):
    __tablename__ = "notifications"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(255))
    body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    unread: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Document(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "documents"

    organization_id: Mapped[Optional[str]] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    owner_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)
    doc_type: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(64), default="uploaded")
    storage_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    file_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class AssessmentAttempt(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "assessment_attempts"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    template_key: Mapped[str] = mapped_column(String(128))
    title: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(64), default="pending")
    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)


class CandidateApproval(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "candidate_approvals"

    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    candidate_name: Mapped[str] = mapped_column(String(255))
    job_title: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(64), default="Pending")
    source: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    requested_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)


class ClientAccount(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "client_accounts"

    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    name: Mapped[str] = mapped_column(String(255))
    industry: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="Active")


class ClientRequisition(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "client_requisitions"

    client_account_id: Mapped[str] = mapped_column(ForeignKey("client_accounts.id"))
    title: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(64), default="Open")
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class Timesheet(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "timesheets"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    placement_ref: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    hours: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(64), default="Submitted")
    week_ending: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)


class Subscription(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "subscriptions"

    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), unique=True)
    plan_name: Mapped[str] = mapped_column(String(64), default="Starter")
    status: Mapped[str] = mapped_column(String(64), default="Active")
    seats: Mapped[int] = mapped_column(Integer, default=5)
    stripe_customer_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)


class TrustRecord(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "trust_records"

    user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)
    organization_id: Mapped[Optional[str]] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="pending")
    kind: Mapped[str] = mapped_column(String(64), default="kyc")


class ModerationDispute(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "moderation_disputes"

    title: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(64), default="open")
    reported_by_user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class WorkspaceSetting(Base):
    __tablename__ = "workspace_settings"

    organization_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    notification_prefs: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SavedItem(Base, SoftIdMixin):
    __tablename__ = "saved_items"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    item_type: Mapped[str] = mapped_column(String(64))  # candidate | job | company
    item_id: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class HmShortlist(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "hm_shortlists"

    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    job_title: Mapped[str] = mapped_column(String(255))
    candidate_name: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(64), default="Review")


class Scorecard(Base, SoftIdMixin, TimestampMixin):
    __tablename__ = "scorecards"

    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    candidate_name: Mapped[str] = mapped_column(String(255))
    interview_round: Mapped[str] = mapped_column(String(64), default="R1")
    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="pending")
