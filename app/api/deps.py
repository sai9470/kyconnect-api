from typing import Annotated, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.infrastructure.db import models
from app.infrastructure.db.session import get_db

bearer = HTTPBearer(auto_error=False)
DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    creds: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer)],
) -> models.User:
    if not creds:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = decode_token(creds.credentials)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
    user = db.get(models.User, payload.get("sub"))
    if not user or user.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


def get_optional_user(
    db: DbSession,
    creds: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer)],
) -> Optional[models.User]:
    if not creds:
        return None
    try:
        return get_current_user(db, creds)
    except HTTPException:
        return None


CurrentUser = Annotated[models.User, Depends(get_current_user)]


def require_roles(*roles: str):
    def _inner(user: CurrentUser, db: DbSession) -> models.User:
        memberships = (
            db.query(models.Membership)
            .filter(models.Membership.user_id == user.id, models.Membership.status == "active")
            .all()
        )
        user_roles = {m.role for m in memberships}
        if not user_roles.intersection(set(roles)):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return user

    return _inner
