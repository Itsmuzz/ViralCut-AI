"""Auth (HS256 JWT), key encryption, signed URLs, rate limiting, SSRF guard."""
import base64
import hashlib
import hmac
import ipaddress
import json
import socket
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


# ---------- JWT (HS256) ----------
def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def create_token(user_id: str, ttl: int = 3600 * 12) -> str:
    header = _b64e(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64e(json.dumps({"sub": user_id, "exp": int(time.time()) + ttl}).encode())
    sig = hmac.new(get_settings().jwt_secret.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64e(sig)}"


def verify_token(token: str) -> str | None:
    try:
        header, payload, sig = token.split(".")
        expected = hmac.new(get_settings().jwt_secret.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64d(sig)):
            return None
        if json.loads(_b64d(header)).get("alg") != "HS256":
            return None
        data = json.loads(_b64d(payload))
        if data.get("exp", 0) < time.time():
            return None
        return data.get("sub")
    except Exception:
        return None


# ---------- API key encryption at rest ----------
def _fernet() -> Fernet:
    key = get_settings().encryption_key
    if not key:  # dev fallback derived from jwt secret; production refuses to start without a key
        key = base64.urlsafe_b64encode(hashlib.sha256(get_settings().jwt_secret.encode()).digest()).decode()
    return Fernet(key.encode())


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken as e:
        raise ValueError("Stored key cannot be decrypted") from e


def mask_secret(value: str) -> str:
    return "••••" + value[-4:] if len(value) > 8 else "••••"


# ---------- Signed download URLs ----------
def sign_download(export_id: str, user_id: str, ttl: int | None = None) -> dict:
    s = get_settings()
    exp = int(time.time()) + (ttl or s.download_url_ttl_seconds)
    sig = hmac.new(s.download_signing_secret.encode(), f"{export_id}:{user_id}:{exp}".encode(), hashlib.sha256).hexdigest()
    return {"exp": exp, "sig": sig}


def verify_download(export_id: str, user_id: str, exp: int, sig: str) -> bool:
    if exp < time.time():
        return False
    expected = hmac.new(
        get_settings().download_signing_secret.encode(), f"{export_id}:{user_id}:{exp}".encode(), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, sig)


# ---------- Rate limiting (in-memory sliding window; use Redis for multi-instance) ----------
class RateLimiter:
    def __init__(self) -> None:
        self.hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str, limit: int, window: int = 60) -> bool:
        now = time.time()
        q = self.hits[key]
        while q and q[0] <= now - window:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


rate_limiter = RateLimiter()


# ---------- SSRF guard ----------
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "music.youtube.com"}


def is_private_ip(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    return a.is_private or a.is_loopback or a.is_link_local or a.is_reserved or a.is_multicast or a.is_unspecified


def validate_public_url(url: str, allowed_hosts: set[str] | None = None, resolve: bool = True) -> str:
    """Return the URL if it is https, allowlisted and resolves only to public IPs; else raise ValueError."""
    p = urlparse(url)
    if p.scheme != "https" or not p.hostname:
        raise ValueError("Only https URLs are allowed")
    if p.username or p.password:
        raise ValueError("Credentials in URLs are not allowed")
    host = p.hostname.lower()
    if allowed_hosts is not None and host not in allowed_hosts:
        raise ValueError("Host is not allowlisted")
    try:
        if is_private_ip(host):
            raise ValueError("Private addresses are not allowed")
        return url  # literal public IP
    except ValueError as e:
        if "Private" in str(e):
            raise
    if resolve:
        try:
            infos = socket.getaddrinfo(host, p.port or 443, proto=socket.IPPROTO_TCP)
        except socket.gaierror as e:
            raise ValueError("Host cannot be resolved") from e
        for info in infos:
            if is_private_ip(info[4][0]):
                raise ValueError("Host resolves to a private address")
    return url


def extract_youtube_id(url: str) -> str:
    """Parse and validate a YouTube URL; return the 11-char video id."""
    import re

    p = urlparse(url)
    if p.scheme not in ("http", "https") or (p.hostname or "").lower() not in YOUTUBE_HOSTS:
        raise ValueError("Not a YouTube URL")
    host = p.hostname.lower()
    vid = None
    if host == "youtu.be":
        vid = p.path.lstrip("/").split("/")[0]
    elif p.path == "/watch":
        from urllib.parse import parse_qs

        vid = parse_qs(p.query).get("v", [None])[0]
    else:
        m = re.match(r"^/(shorts|embed|live)/([\w-]{11})", p.path)
        vid = m.group(2) if m else None
    if not vid or not re.fullmatch(r"[\w-]{11}", vid):
        raise ValueError("Could not find a video id in the URL")
    return vid
