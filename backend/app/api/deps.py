from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from app.core.security import rate_limiter, verify_token

bearer = HTTPBearer(auto_error=False)

# One local owner for a private, single-user instance. Never enable this on a public host.
PERSONAL_USER_ID = "personal-local-user"


def current_user(request: Request, cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    settings = get_settings()
    if settings.personal_mode and not settings.is_production:
        user = PERSONAL_USER_ID
    else:
        if not cred:
            raise HTTPException(401, "Authentication required")
        user = verify_token(cred.credentials)
        if not user:
            raise HTTPException(401, "Invalid or expired token")
    if not rate_limiter.allow(user, settings.rate_limit_per_minute):
        raise HTTPException(429, "Rate limit exceeded")
    return user
