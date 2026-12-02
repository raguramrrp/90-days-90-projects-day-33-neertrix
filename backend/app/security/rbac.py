from typing import Callable

from fastapi import Depends, HTTPException, status

from app.models.auth import User
from app.security.auth import get_current_user


def require_permissions(*required_codes: str) -> Callable[[User], User]:
    """FastAPI dependency enforcing granular RBAC permission codes."""

    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if "system_administrator" in current_user.role_slugs:
            return current_user
        user_perms = set(current_user.permission_codes)
        missing = [code for code in required_codes if code not in user_perms]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied. Missing required access: {', '.join(missing)}",
            )
        return current_user

    return dependency


def has_permission(user: User, permission_code: str) -> bool:
    if "system_administrator" in user.role_slugs:
        return True
    return permission_code in set(user.permission_codes)
