from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user, request_meta
from app.core.rate_limit import rate_limit
from app.core.security import create_access_token, hash_password, hash_token, new_opaque_token, verify_password
from app.db import get_db
from app.models import AuthToken, Role, User, UserProfile
from app.schemas import EmailIn, LoginIn, RegisterIn, ResetIn, TokenIn
from app.serializers import user_out
from app.services.audit import audit
from app.services.notify import notify, send_email

router = APIRouter(prefix="/api/auth", tags=["auth"])
settings = get_settings()
MAX_FAILED = 5
LOCK_MINUTES = 15


def _issue(db: Session, user: User, purpose: str, hours: int) -> str:
    raw, hashed = new_opaque_token()
    db.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=hashed,
                     expires_at=datetime.now(timezone.utc) + timedelta(hours=hours)))
    return raw


def _consume(db: Session, raw: str, purpose: str) -> User:
    tok = db.scalar(select(AuthToken).where(AuthToken.token_hash == hash_token(raw), AuthToken.purpose == purpose))
    now = datetime.now(timezone.utc)
    if not tok or tok.used_at is not None or tok.expires_at.replace(tzinfo=tok.expires_at.tzinfo or timezone.utc) < now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This link is invalid or has expired")
    tok.used_at = now
    return db.get(User, tok.user_id)


def _dev_link(path: str, raw: str) -> dict:
    """Only when SMTP is not configured and not in production: expose the link so
    the flow can be completed locally. Clearly labelled for developers."""
    if settings.smtp_enabled or settings.is_production:
        return {}
    return {"dev_link": f"{settings.FRONTEND_URL}{path}?token={raw}", "dev_note": "SMTP not configured – development-only link"}


def _send_verification(db: Session, user: User) -> dict:
    raw = _issue(db, user, "verify_email", 48)
    link = f"{settings.FRONTEND_URL}/verify-email?token={raw}"
    send_email(user.email, "Verify your email address",
               f"Assalam-o-Alaikum {user.full_name},\n\nPlease verify your JUSTICE AI account:\n{link}\n\nThis link expires in 48 hours.")
    return _dev_link("/verify-email", raw)


@router.post("/register", status_code=201, dependencies=[Depends(rate_limit("auth"))])
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    role = db.scalar(select(Role).where(Role.name == body.role))
    user = User(email=email, password_hash=hash_password(body.password), full_name=body.full_name.strip(),
                role_id=role.id, preferred_language=body.preferred_language)
    user.profile = UserProfile(professional_status="pending" if body.role == "legal_professional" else "none")
    db.add(user)
    db.flush()
    extra = _send_verification(db, user)
    notify(db, user, "account", "Welcome to JUSTICE AI",
           "Your account was created. Please verify your email to submit complaints." +
           (" Your professional status will be reviewed after you submit your bar enrolment details." if body.role == "legal_professional" else ""),
           "/app/profile", email=False)
    audit(db, user.id, "auth.register", "user", user.id, meta=request_meta(request))
    db.commit()
    return {"user": user_out(user), "message": "Account created. Check your email to verify your address.", **extra}


@router.post("/login", dependencies=[Depends(rate_limit("auth"))])
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    now = datetime.now(timezone.utc)
    generic = HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    if not user or user.deleted_at is not None:
        verify_password(body.password, "$2b$04$invalidinvalidinvalidinvalidinvalidinvalidinvalidinva")  # timing
        raise generic
    if user.locked_until and user.locked_until.replace(tzinfo=user.locked_until.tzinfo or timezone.utc) > now:
        raise HTTPException(status.HTTP_423_LOCKED, "Too many failed attempts. Try again in a few minutes.")
    if not verify_password(body.password, user.password_hash):
        user.failed_logins += 1
        if user.failed_logins >= MAX_FAILED:
            user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
            user.failed_logins = 0
        audit(db, user.id, "auth.login_failed", "user", user.id, meta=request_meta(request))
        db.commit()
        raise generic
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account has been deactivated")
    user.failed_logins = 0
    user.locked_until = None
    user.last_login_at = now
    audit(db, user.id, "auth.login", "user", user.id, meta=request_meta(request))
    db.commit()
    return {"access_token": create_access_token(user.id, user.role_name), "token_type": "bearer", "user": user_out(user)}


@router.post("/verify-email")
def verify_email(body: TokenIn, request: Request, db: Session = Depends(get_db)):
    user = _consume(db, body.token, "verify_email")
    user.email_verified = True
    audit(db, user.id, "auth.email_verified", "user", user.id, meta=request_meta(request))
    db.commit()
    return {"message": "Email verified. You can now submit complaints."}


@router.post("/resend-verification", dependencies=[Depends(rate_limit("auth"))])
def resend_verification(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.email_verified:
        return {"message": "Your email is already verified."}
    extra = _send_verification(db, user)
    db.commit()
    return {"message": "Verification email sent.", **extra}


@router.post("/forgot-password", dependencies=[Depends(rate_limit("auth"))])
def forgot_password(body: EmailIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower(), User.deleted_at.is_(None)))
    extra: dict = {}
    if user and user.is_active:
        raw = _issue(db, user, "reset_password", 1)
        link = f"{settings.FRONTEND_URL}/reset-password?token={raw}"
        send_email(user.email, "Reset your password", f"Use this link within 1 hour to reset your password:\n{link}\n\nIf you did not request this, ignore this email.")
        audit(db, user.id, "auth.password_reset_requested", "user", user.id, meta=request_meta(request))
        extra = _dev_link("/reset-password", raw)
        db.commit()
    # identical response whether or not the account exists
    return {"message": "If an account exists for that email, a reset link has been sent.", **extra}


@router.post("/reset-password", dependencies=[Depends(rate_limit("auth"))])
def reset_password(body: ResetIn, request: Request, db: Session = Depends(get_db)):
    user = _consume(db, body.token, "reset_password")
    user.password_hash = hash_password(body.new_password)
    user.failed_logins = 0
    user.locked_until = None
    notify(db, user, "security", "Your password was changed", "If this wasn't you, contact support immediately.", "/app/profile")
    audit(db, user.id, "auth.password_reset", "user", user.id, meta=request_meta(request))
    db.commit()
    return {"message": "Password updated. You can now sign in."}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_out(user)
