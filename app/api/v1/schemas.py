from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, EmailStr, Field


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str
    user: "UserOut"


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str
    role: str
    company_name: Optional[str] = None
    seeker_signup_type: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    role: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=6)


class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str
    organization_id: Optional[str] = None
    organization_name: Optional[str] = None
    seeker_signup_type: Optional[str] = None

    model_config = {"from_attributes": True}


class CandidateIn(BaseModel):
    full_name: str
    job_title: str
    email: Optional[str] = None
    location: Optional[str] = None
    visa_status: Optional[str] = None
    experience_years: int = 0
    education: Optional[str] = None
    skills: List[str] = []
    is_hotlisted: bool = False
    notes: Optional[str] = None


class CandidateOut(CandidateIn):
    id: str
    organization_id: Optional[str] = None
    created_at: Optional[datetime] = None


class JobIn(BaseModel):
    title: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    min_rate: Optional[float] = None
    max_rate: Optional[float] = None
    currency: str = "USD"
    description: Optional[str] = None
    visa_notes: Optional[str] = None
    is_public: bool = True
    status: str = "Active"


class JobOut(JobIn):
    id: str
    organization_id: Optional[str] = None
    created_at: Optional[datetime] = None


class SubmittalIn(BaseModel):
    job_id: str
    candidate_id: str
    bill_rate: Optional[float] = None
    pay_rate: Optional[float] = None
    notes: Optional[str] = None


class SubmittalOut(BaseModel):
    id: str
    job_id: str
    candidate_id: str
    stage: str
    status: str
    bill_rate: Optional[float] = None
    pay_rate: Optional[float] = None
    notes: Optional[str] = None


class MessageIn(BaseModel):
    text: str


class ThreadOut(BaseModel):
    id: str
    subject: Optional[str] = None
    status: str
    job_id: Optional[str] = None
    candidate_id: Optional[str] = None


class MessageOut(BaseModel):
    id: str
    chat_thread_id: str
    sender_user_id: str
    text: str
    created_at: datetime


class NotificationOut(BaseModel):
    id: str
    kind: str
    title: str
    body: Optional[str] = None
    unread: bool
    created_at: datetime


class DocumentOut(BaseModel):
    id: str
    doc_type: str
    status: str
    file_name: Optional[str] = None
    storage_url: Optional[str] = None


class AssessmentOut(BaseModel):
    id: str
    template_key: str
    title: str
    status: str
    score: Optional[float] = None
    attempts: int


class ApprovalOut(BaseModel):
    id: str
    candidate_name: str
    job_title: str
    status: str
    source: Optional[str] = None


class AnalyticsOut(BaseModel):
    jobs_active: int
    candidates_hotlisted: int
    submittals_open: int
    notifications_unread: int
    extras: dict[str, Any] = {}


class IntegrationStatusOut(BaseModel):
    email: str
    linkedin_oauth: bool
    s3: bool
    stripe: bool
    idv: bool
    realtime_chat: bool


class OkMessage(BaseModel):
    message: str
    detail: Optional[Any] = None
