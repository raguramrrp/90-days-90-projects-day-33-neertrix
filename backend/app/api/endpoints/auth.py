from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import to_ist, utc_now
from app.database.session import get_db
from app.models.auth import Role, User
from app.schemas.common import LoginRequest, UserCreateRequest, UserUpdateRequest
from app.security.auth import create_access_token, get_current_user, hash_password, verify_password
from app.security.rbac import require_permissions
from app.services.audit_service import record_audit_log

router = APIRouter(tags=["Authentication & Users"])


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "is_active": user.is_active,
        "phone": user.phone,
        "roles": [{"slug": r.slug, "name": r.name} for r in user.roles],
        "role_slugs": user.role_slugs,
        "permissions": user.permission_codes,
        "last_login_ist": to_ist(user.last_login_at).isoformat() if user.last_login_at else None,
    }


@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == payload.username))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled.")
    user.last_login_at = utc_now()
    record_audit_log(
        db,
        user=user,
        category="user_action",
        action="login",
        asset_type="user",
        asset_id=user.id,
        asset_label=user.username,
        outcome="confirmed",
    )
    db.commit()
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.get("/auth/me")
def me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.get("/roles")
def list_roles(
    _: User = Depends(require_permissions("users.manage")),
    db: Session = Depends(get_db),
):
    roles = db.scalars(select(Role).order_by(Role.id)).unique().all()
    return [
        {
            "id": r.id,
            "slug": r.slug,
            "name": r.name,
            "description": r.description,
            "permissions": [p.code for p in r.permissions],
        }
        for r in roles
    ]


@router.get("/users")
def list_users(
    _: User = Depends(require_permissions("users.manage")),
    db: Session = Depends(get_db),
):
    users = db.scalars(select(User).order_by(User.id)).unique().all()
    return [_serialize_user(u) for u in users]


@router.post("/users", status_code=201)
def create_user(
    payload: UserCreateRequest,
    current_user: User = Depends(require_permissions("users.manage")),
    db: Session = Depends(get_db),
):
    if db.scalar(select(User).where((User.username == payload.username) | (User.email == payload.email))):
        raise HTTPException(status_code=409, detail="Username or email already exists.")
    roles = db.scalars(select(Role).where(Role.slug.in_(payload.role_slugs))).unique().all()
    if not roles:
        raise HTTPException(status_code=400, detail="At least one valid role slug is required.")
    usr = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        phone=payload.phone,
        is_active=True,
    )
    usr.roles = list(roles)
    db.add(usr)
    db.flush()
    record_audit_log(
        db,
        user=current_user,
        category="user_action",
        action="create_user",
        asset_type="user",
        asset_id=usr.id,
        asset_label=usr.username,
        requested_state={"roles": payload.role_slugs},
        outcome="confirmed",
    )
    db.commit()
    return _serialize_user(usr)


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    current_user: User = Depends(require_permissions("users.manage")),
    db: Session = Depends(get_db),
):
    usr = db.get(User, user_id)
    if not usr:
        raise HTTPException(status_code=404, detail="User not found.")
    prev = {"is_active": usr.is_active, "roles": usr.role_slugs}
    if payload.full_name is not None:
        usr.full_name = payload.full_name
    if payload.email is not None:
        usr.email = payload.email
    if payload.is_active is not None:
        if usr.id == current_user.id and not payload.is_active:
            raise HTTPException(status_code=400, detail="Cannot deactivate your own active account.")
        usr.is_active = payload.is_active
    if payload.password is not None:
        usr.password_hash = hash_password(payload.password)
    if payload.role_slugs is not None:
        roles = db.scalars(select(Role).where(Role.slug.in_(payload.role_slugs))).unique().all()
        if not roles:
            raise HTTPException(status_code=400, detail="Invalid role slugs provided.")
        usr.roles = list(roles)

    record_audit_log(
        db,
        user=current_user,
        category="user_action",
        action="update_user",
        asset_type="user",
        asset_id=usr.id,
        asset_label=usr.username,
        previous_state=prev,
        requested_state={"is_active": usr.is_active, "roles": usr.role_slugs},
        outcome="confirmed",
    )
    db.commit()
    return _serialize_user(usr)
