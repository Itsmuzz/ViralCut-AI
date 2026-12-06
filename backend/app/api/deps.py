from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from app.core.security import rate_limiter, verify_token

bearer = HTTPBearer(auto_error=False)


def current_user(request: Request, cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if not cred:
        raise HTTPException(401, "Authentication required")
    user = verify_token(cred.credentials)
    if not user:
        raise HTTPException(401, "Invalid or expired token")
    if not rate_limiter.allow(user, get_settings().rate_limit_per_minute):
        raise HTTPException(429, "Rate limit exceeded")
    return user
