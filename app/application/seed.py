from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.infrastructure.db import models


def seed_if_empty(db: Session) -> None:
    if db.query(models.User).count() > 0:
        return

    org = models.Organization(
        name="Apex Staffing Corp",
        org_type="staffing",
        location="Dallas, TX",
        verification_status="verified",
        logo_text="AS",
    )
    db.add(org)
    db.flush()

    demo_users = [
        ("recruiter@kyconnect.demo", "Recruiter Demo", "Recruiter"),
        ("bench@kyconnect.demo", "Bench Demo", "Bench Sales"),
        ("seeker@kyconnect.demo", "Seeker Demo", "Job Seeker"),
        ("employer@kyconnect.demo", "Employer Demo", "Employer Admin"),
        ("hm@kyconnect.demo", "HM Demo", "Hiring Manager"),
        ("client@kyconnect.demo", "Client Demo", "End Client"),
        ("admin@kyconnect.demo", "Platform Demo", "Platform Admin"),
    ]
    password = hash_password("Password123!")
    created: dict[str, models.User] = {}
    for email, name, role in demo_users:
        user = models.User(email=email, password_hash=password, full_name=name, initials=name[:2].upper(), email_verified=True)
        db.add(user)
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
                company_name=org.name,
                seeker_signup_type="own" if role == "Job Seeker" else None,
                bio=f"Demo {role} account",
            )
        )
        created[role] = user

    db.add(models.Subscription(organization_id=org.id, plan_name="Growth", seats=15))

    for i, (title, loc) in enumerate(
        [
            ("AWS Kubernetes Solutions Architect", "Remote"),
            ("React Frontend Engineer", "Austin, TX"),
            ("Java Full Stack Developer", "New York, NY"),
        ]
    ):
        db.add(
            models.Job(
                organization_id=org.id,
                title=title,
                location=loc,
                status="Active",
                employment_type="C2C",
                min_rate=70 + i * 5,
                max_rate=95 + i * 5,
                description=f"Demo requirement for {title}",
                is_public=True,
                created_by_user_id=created["Recruiter"].id,
            )
        )

    for name, title, skills in [
        ("Surendra Kumar", "AWS Kubernetes Solutions Architect", "AWS EKS,Docker,Terraform"),
        ("Priya Shah", "React Engineer", "React,TypeScript,Vite"),
        ("James Okonkwo", "Java Developer", "Java,Spring,Kafka"),
    ]:
        db.add(
            models.Candidate(
                organization_id=org.id,
                full_name=name,
                job_title=title,
                location="USA",
                visa_status="H1B",
                experience_years=10,
                skills_csv=skills,
                is_hotlisted=True,
                posted_by_user_id=created["Bench Sales"].id,
            )
        )

    for key, title in [
        ("onboard-profile", "Profile & Resume Onboarding Assessment"),
        ("skills-core", "Core Skills Assessment"),
    ]:
        db.add(
            models.AssessmentAttempt(
                user_id=created["Job Seeker"].id,
                template_key=key,
                title=title,
                status="pending",
            )
        )

    db.add(
        models.ClientAccount(organization_id=org.id, name="Northwind MSP", industry="Technology", status="Active")
    )
    db.flush()
    account = db.query(models.ClientAccount).first()
    if account:
        db.add(models.ClientRequisition(client_account_id=account.id, title="Platform SRE", location="Remote"))

    db.add(
        models.HmShortlist(
            organization_id=org.id,
            job_title="AWS Kubernetes Solutions Architect",
            candidate_name="Surendra Kumar",
            status="Review",
        )
    )
    db.add(
        models.Notification(
            user_id=created["Recruiter"].id,
            kind="welcome",
            title="Welcome to KyConnect",
            body="Demo data is seeded. Password for all demos: Password123!",
        )
    )
    db.add(models.TrustRecord(organization_id=org.id, kind="kyc", status="verified"))
    db.add(
        models.ModerationDispute(
            title="Sample dispute",
            details="Placeholder moderation case",
            reported_by_user_id=created["Platform Admin"].id,
        )
    )
    db.commit()
