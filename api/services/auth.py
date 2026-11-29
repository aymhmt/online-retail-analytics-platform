from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import bcrypt
import jwt

JWT_ALGORITHM = "HS256"
TOKEN_TTL_MINUTES = 60
VALID_ROLES = {"ADMIN", "DATA_ANALYST", "DATA_ENGINEER", "VIEWER"}
ROLE_PERMISSIONS = {
    "ADMIN": {"*"},
    "DATA_ANALYST": {"analytics", "customers", "accounts", "ml", "ai", "lineage", "catalog", "quality"},
    "DATA_ENGINEER": {"quality", "etl", "lineage", "catalog", "analytics", "customers", "accounts", "sources", "logs"},
    "VIEWER": {"analytics", "quality", "lineage", "catalog"},
}
PREFIX_PATH_PERMISSIONS = (
    ("/api/analytics/", "analytics"),
    ("/api/customers", "customers"),
    ("/api/ml/", "ml"),
    ("/api/ai/", "ai"),
)
EXACT_PATH_PERMISSIONS = {
    "/api/kpis": "analytics",
    "/api/accounts": "accounts",
    "/api/segments": "ml",
    "/api/churn": "ml",
    "/api/anomalies": "ml",
    "/api/forecast": "ml",
    "/api/lineage": "lineage",
    "/api/catalog": "catalog",
    "/api/data-sources": "sources",
    "/api/data-quality": "quality",
    "/api/etl/runs": "etl",
    "/api/logs": "logs",
}


class AuthenticationConfigurationError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def get_auth_users() -> dict[str, dict[str, str]]:
    raw_users = os.getenv("VEGA_AUTH_USERS_JSON", "").strip()
    if not raw_users:
        return {}
    try:
        configured = json.loads(raw_users)
    except json.JSONDecodeError as error:
        raise AuthenticationConfigurationError("VEGA_AUTH_USERS_JSON geçerli JSON olmalıdır.") from error
    if not isinstance(configured, list):
        raise AuthenticationConfigurationError("VEGA_AUTH_USERS_JSON kullanıcı nesnelerinden oluşan liste olmalıdır.")
    users = {}
    for entry in configured:
        if not isinstance(entry, dict):
            raise AuthenticationConfigurationError("Kullanıcı girdisi nesne olmalıdır.")
        username = entry.get("username")
        password_hash = entry.get("password_hash")
        role = entry.get("role")
        if not isinstance(username, str) or not username or not isinstance(password_hash, str):
            raise AuthenticationConfigurationError("Her kullanıcı username ve bcrypt password_hash içermelidir.")
        if role not in VALID_ROLES:
            raise AuthenticationConfigurationError(f"Kullanıcı rolü desteklenmiyor: {role}")
        users[username] = {"password_hash": password_hash, "role": role}
    return users


def auth_enabled() -> bool:
    return os.getenv("VEGA_AUTH_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}


def create_access_token(username: str, role: str) -> tuple[str, int]:
    secret = os.getenv("VEGA_JWT_SECRET", "")
    if len(secret) < 32:
        raise AuthenticationConfigurationError("VEGA_JWT_SECRET auth için en az 32 karakter olmalıdır.")
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_TTL_MINUTES)
    token = jwt.encode({"sub": username, "role": role, "exp": expires_at}, secret, algorithm=JWT_ALGORITHM)
    return token, TOKEN_TTL_MINUTES * 60


def authenticate_user(username: str, password: str) -> dict | None:
    user = get_auth_users().get(username)
    if user is None:
        return None
    try:
        valid = bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8"))
    except ValueError:
        return None
    if not valid:
        return None
    return {"username": username, "role": user["role"]}


def decode_access_token(token: str) -> dict:
    secret = os.getenv("VEGA_JWT_SECRET", "")
    if len(secret) < 32:
        raise AuthenticationConfigurationError("VEGA_JWT_SECRET auth için en az 32 karakter olmalıdır.")
    payload = jwt.decode(token, secret, algorithms=[JWT_ALGORITHM])
    username = payload.get("sub")
    role = payload.get("role")
    if not isinstance(username, str) or role not in VALID_ROLES:
        raise jwt.InvalidTokenError("Token claim’leri geçersiz.")
    return {"username": username, "role": role}


def role_can_access(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set()) or "*" in ROLE_PERMISSIONS.get(role, set())


def permission_for_path(path: str) -> str:
    if path in EXACT_PATH_PERMISSIONS:
        return EXACT_PATH_PERMISSIONS[path]
    for prefix, permission in PREFIX_PATH_PERMISSIONS:
        if path.startswith(prefix):
            return permission
    return "analytics"
