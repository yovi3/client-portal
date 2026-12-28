import datetime
import secrets
import requests
import hashlib
import base64
import logging
import re

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, Cookie
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import auth, crud, models, schemas, database
from ..config import get_settings
from ..deps import get_current_user
from ..services.rate_limit import client_ip, login_limiter, refresh_limiter
from .utils import (
    OAUTH_NONCE_COOKIE,
    OAUTH_STATE_COOKIE,
    REFRESH_GRACE_SECONDS,
    as_utc,
    clear_auth_cookies,
    create_session_cookies,
    hash_session_token,
    revoke_all_user_sessions,
    set_auth_cookie,
    set_refresh_cookie,
    utcnow,
)


router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()
OAUTH_VERIFIER_COOKIE = "oauth_verifier"
AZURE_SCOPE = "openid profile email User.Read offline_access"
GRAPH_MEMBER_GROUPS_URL = "https://graph.microsoft.com/v1.0/me/getMemberGroups"
GRAPH_MEMBER_OF_URL = "https://graph.microsoft.com/v1.0/me/memberOf?$select=id,displayName"
logger = logging.getLogger(__name__)


def _normalize_group_key(group_key: str) -> str:
    return (group_key or "").strip().lower()


UUID_PATTERN = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)


def _looks_like_uuid(value: str) -> bool:
    return bool(UUID_PATTERN.match((value or "").strip()))


def _contains_name_based_groups(values: list[str]) -> bool:
    return any(value and not _looks_like_uuid(value) for value in values)


def _resolve_role_from_groups(group_identifiers: list[str]) -> tuple[str | None, str | None]:
    normalized_identifiers = {_normalize_group_key(group_id) for group_id in group_identifiers}
    normalized_role_map = {
        _normalize_group_key(group_id): role
        for group_id, role in settings.azure_group_role_map.items()
    }
    matches = {normalized_role_map.get(group_id) for group_id in normalized_identifiers}
    matches = {role for role in matches if role}
    for role in settings.azure_role_priority:
        if role in matches:
            return role, "azure_group_map"
    return None, None


def _fetch_graph_group_ids(access_token: str | None) -> list[str]:
    if not access_token:
        return []
    try:
        response = requests.post(
            GRAPH_MEMBER_GROUPS_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            json={"securityEnabledOnly": False},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        values = data.get("value", [])
        if isinstance(values, list):
            return [str(value) for value in values]
    except Exception as exc:
        logger.warning("Failed to fetch Azure groups from Graph: %s", exc)
    return []


def _fetch_graph_group_names(access_token: str | None) -> list[str]:
    if not access_token:
        return []
    try:
        response = requests.get(
            GRAPH_MEMBER_OF_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        values = data.get("value", [])
        if not isinstance(values, list):
            return []
        names: list[str] = []
        for value in values:
            if not isinstance(value, dict):
                continue
            display_name = value.get("displayName")
            if display_name:
                names.append(str(display_name))
        return names
    except Exception as exc:
        logger.warning("Failed to fetch Azure group names from Graph: %s", exc)
    return []


def _extract_group_ids(payload: dict, access_token: str | None) -> list[str]:
    token_groups = payload.get("groups")
    if isinstance(token_groups, list):
        return [str(group_id) for group_id in token_groups]

    claim_names = payload.get("_claim_names") or {}
    if isinstance(claim_names, dict) and "groups" in claim_names:
        return _fetch_graph_group_ids(access_token)

    return _fetch_graph_group_ids(access_token)


def _extract_group_identifiers(payload: dict, access_token: str | None) -> tuple[list[str], list[str]]:
    group_ids = _extract_group_ids(payload, access_token)
    # Fetch group names only when config seems to rely on names.
    configured_group_keys = list(settings.azure_group_role_map.keys()) + list(settings.azure_allowed_group_ids)
    requires_name_lookup = any(key and not _looks_like_uuid(key) for key in configured_group_keys)
    group_names = _fetch_graph_group_names(access_token) if requires_name_lookup else []
    combined = list(dict.fromkeys([*group_ids, *group_names]))
    return group_ids, combined


@router.get("/options")
def auth_options():
    """Which sign-in methods the sign-in page should offer. Public: shown before sign-in."""
    return {"password_login": settings.password_login_enabled, "microsoft_login": True}


LOGIN_MAX_FAILURES = 10
LOGIN_WINDOW_SECONDS = 15 * 60
REFRESH_MAX_REQUESTS = 60
REFRESH_WINDOW_SECONDS = 5 * 60


@router.post("/login", response_model=schemas.User)
def auth_login(
    credentials: schemas.UserLogin,
    request: Request,
    response: Response,
    db: Session = Depends(database.get_db),
):
    if not settings.password_login_enabled:
        raise HTTPException(status_code=403, detail="Email and password sign-in is turned off. Use Sign in with Microsoft.")
    ip_key = f"ip:{client_ip(request)}"
    email_key = f"email:{(credentials.email or '').strip().lower()}"
    wait = max(
        login_limiter.retry_after(ip_key, LOGIN_MAX_FAILURES, LOGIN_WINDOW_SECONDS),
        login_limiter.retry_after(email_key, LOGIN_MAX_FAILURES, LOGIN_WINDOW_SECONDS),
    )
    if wait:
        raise HTTPException(
            status_code=429,
            detail="Too many sign-in attempts. Wait a few minutes and try again.",
            headers={"Retry-After": str(wait)},
        )
    user = crud.authenticate_user(db, credentials.email, credentials.password)
    if not user:
        login_limiter.record(ip_key, LOGIN_WINDOW_SECONDS)
        login_limiter.record(email_key, LOGIN_WINDOW_SECONDS)
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    login_limiter.reset(email_key)
    if not user.auth_provider:
        user.auth_provider = "local"
    if not user.effective_role_source:
        user.effective_role_source = "local"
    db.commit()
    db.refresh(user)
    create_session_cookies(response, db, user)
    return user


class RefreshRequest(BaseModel):
    active: bool = True


def _unauthorized_session(detail: str) -> JSONResponse:
    res = JSONResponse(status_code=401, content={"detail": detail})
    clear_auth_cookies(res)
    return res


@router.post("/refresh")
def auth_refresh(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = Body(default=None),
    refresh_token: str | None = Cookie(None, alias=settings.refresh_cookie_name),
    db: Session = Depends(database.get_db),
):
    """Issue a fresh short-lived access JWT from the HttpOnly refresh cookie.

    Rotates the refresh token with a short grace window so two browser tabs refreshing
    at the same moment don't kick each other out. Background polls pass active=false so
    they can keep an active workday alive within SESSION_IDLE_MINUTES without resetting
    the idle clock on an unattended workstation.
    """
    ip_key = f"refresh:{client_ip(request)}"
    wait = refresh_limiter.retry_after(ip_key, REFRESH_MAX_REQUESTS, REFRESH_WINDOW_SECONDS)
    if wait:
        raise HTTPException(
            status_code=429,
            detail="Too many session refresh requests. Try again in a moment.",
            headers={"Retry-After": str(wait)},
        )
    refresh_limiter.record(ip_key, REFRESH_WINDOW_SECONDS)

    if not refresh_token:
        return _unauthorized_session("Not authenticated.")

    now = utcnow()
    token_hash = hash_session_token(refresh_token)
    session = (
        db.query(models.UserSession)
        .filter(
            (models.UserSession.token_hash == token_hash)
            | (models.UserSession.previous_token_hash == token_hash)
        )
        .first()
    )
    if not session or session.revoked_at is not None:
        return _unauthorized_session("Session expired.")

    matched_previous = session.token_hash != token_hash
    if matched_previous:
        grace_until = as_utc(session.previous_token_grace_until)
        if not grace_until or now > grace_until:
            # Reuse of an already-rotated token outside the concurrent-tab window: revoke.
            session.revoked_at = now
            db.commit()
            return _unauthorized_session("Session expired.")

    expires_at = as_utc(session.expires_at)
    last_seen = as_utc(session.last_seen_at)
    idle_limit = datetime.timedelta(minutes=settings.session_idle_minutes)
    if now >= expires_at or (now - last_seen) > idle_limit:
        session.revoked_at = now
        db.commit()
        return _unauthorized_session("Session expired.")

    user = crud.get_user_by_id(db, session.user_id)
    if not user:
        session.revoked_at = now
        db.commit()
        return _unauthorized_session("User not found.")

    active = payload.active if payload is not None else True
    if matched_previous:
        if active:
            session.last_seen_at = now
            db.commit()
        # Keep the newer rotated refresh cookie written by the sibling tab intact.
        set_auth_cookie(response, user, session_id=session.id)
        return {"status": "ok", "expires_in": settings.access_token_expire_minutes * 60}

    new_raw = secrets.token_urlsafe(48)
    session.previous_token_hash = session.token_hash
    session.previous_token_grace_until = now + datetime.timedelta(seconds=REFRESH_GRACE_SECONDS)
    session.token_hash = hash_session_token(new_raw)
    if active:
        session.last_seen_at = now
    db.commit()

    remaining_seconds = max(1, int((expires_at - now).total_seconds()))
    set_auth_cookie(response, user, session_id=session.id)
    set_refresh_cookie(response, new_raw, remaining_seconds)
    return {"status": "ok", "expires_in": settings.access_token_expire_minutes * 60}


@router.post("/logout")
def auth_logout(
    response: Response,
    refresh_token: str | None = Cookie(None, alias=settings.refresh_cookie_name),
    db: Session = Depends(database.get_db),
):
    if refresh_token:
        token_hash = hash_session_token(refresh_token)
        session = (
            db.query(models.UserSession)
            .filter(
                (models.UserSession.token_hash == token_hash)
                | (models.UserSession.previous_token_hash == token_hash)
            )
            .first()
        )
        if session and session.revoked_at is None:
            session.revoked_at = utcnow()
            db.commit()
    clear_auth_cookies(response)
    return {"status": "ok"}


@router.post("/logout-all")
def auth_logout_all(
    response: Response,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Revoke every active browser session for the signed-in user."""
    revoked = revoke_all_user_sessions(db, current_user.id)
    clear_auth_cookies(response)
    return {"status": "ok", "revoked": revoked}


@router.get("/me", response_model=schemas.User)
def auth_me(current_user: models.User = Depends(get_current_user)):
    return current_user


@router.get("/azure/start")
def azure_start():
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("utf-8")).digest()
    ).decode("utf-8").rstrip("=")

    auth_url = (
        f"https://login.microsoftonline.com/{settings.azure_tenant_id}/oauth2/v2.0/authorize"
        f"?client_id={settings.azure_client_id}"
        f"&response_type=code"
        f"&redirect_uri={settings.azure_redirect_uri}"
        f"&scope={AZURE_SCOPE.replace(' ', '%20')}"
        f"&response_mode=query"
        f"&state={state}"
        f"&nonce={nonce}"
        f"&code_challenge_method=S256"
        f"&code_challenge={challenge}"
    )

    response = RedirectResponse(url=auth_url)
    response.set_cookie(
        OAUTH_STATE_COOKIE, state, httponly=True, samesite="lax", secure=settings.cookie_secure, max_age=600, path="/"
    )
    response.set_cookie(
        OAUTH_NONCE_COOKIE, nonce, httponly=True, samesite="lax", secure=settings.cookie_secure, max_age=600, path="/"
    )
    response.set_cookie(
        OAUTH_VERIFIER_COOKIE, verifier, httponly=True, samesite="lax", secure=settings.cookie_secure, max_age=600, path="/"
    )
    return response


@router.get("/azure/callback")
def azure_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
    oauth_state: str | None = Cookie(None, alias=OAUTH_STATE_COOKIE),
    oauth_nonce: str | None = Cookie(None, alias=OAUTH_NONCE_COOKIE),
    oauth_verifier: str | None = Cookie(None, alias=OAUTH_VERIFIER_COOKIE),
    db: Session = Depends(database.get_db),
):
    if error:
        raise HTTPException(status_code=400, detail=error_description or error)
    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing authorization code or state")
    if not oauth_state or state != oauth_state:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")
    if not oauth_verifier:
        raise HTTPException(status_code=400, detail="Missing PKCE verifier")

    token_url = f"https://login.microsoftonline.com/{settings.azure_tenant_id}/oauth2/v2.0/token"
    data = {
        "client_id": settings.azure_client_id,
        "client_secret": settings.azure_client_secret,
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": settings.azure_redirect_uri,
        "scope": AZURE_SCOPE,
        "code_verifier": oauth_verifier,
    }
    token_resp = requests.post(token_url, data=data, timeout=10)
    try:
        token_resp.raise_for_status()
    except requests.exceptions.HTTPError as e:
        logger.error(f"Azure Token Exchange Error: {token_resp.text}")
        raise HTTPException(status_code=400, detail=f"Azure Token Exchange Error: {token_resp.text}")
    
    token_data = token_resp.json()
    try:
        id_token = token_data.get("id_token")
        access_token = token_data.get("access_token")
        if not id_token:
            raise HTTPException(status_code=401, detail="Missing id_token from Azure")

        payload = auth.verify_azure_token(id_token)
        token_nonce = payload.get("nonce")
        if oauth_nonce and token_nonce and oauth_nonce != token_nonce:
            raise HTTPException(status_code=401, detail="Invalid token nonce")

        aad_id = payload.get("oid")
        email = payload.get("preferred_username") or payload.get("email")
        name = payload.get("name") or email
        token_tenant_id = payload.get("tid")
        if not aad_id or not email:
            raise HTTPException(status_code=401, detail="Azure token missing oid or email")
        if settings.azure_tenant_id and token_tenant_id != settings.azure_tenant_id:
            raise HTTPException(status_code=403, detail="Tenant is not allowed.")

        group_ids, group_identifiers = _extract_group_identifiers(payload, access_token)
        configured_allowed_groups = list(set(settings.azure_allowed_group_ids) or set(settings.azure_group_role_map.keys()))
        normalized_allowed_groups = {
            _normalize_group_key(group_id)
            for group_id in configured_allowed_groups
            if _normalize_group_key(group_id)
        }
        if not normalized_allowed_groups:
            raise HTTPException(status_code=500, detail="Azure allowed groups are not configured.")
        normalized_user_groups = {_normalize_group_key(group_id) for group_id in group_identifiers}
        uses_name_based_allowed_groups = _contains_name_based_groups(configured_allowed_groups)
        received_name_based_groups = _contains_name_based_groups(group_identifiers)
        if uses_name_based_allowed_groups and not received_name_based_groups:
            raise HTTPException(
                status_code=403,
                detail=(
                    "Access denied. Portal allowlist uses Entra group names, but this login returned only group IDs "
                    "(or no groups). Configure AZURE_GROUP_ROLE_MAP / AZURE_ALLOWED_GROUP_IDS with Entra group "
                    "Object IDs, or grant Microsoft Graph GroupMember.Read.All consent."
                ),
            )
        if not normalized_user_groups.intersection(normalized_allowed_groups):
            raise HTTPException(
                status_code=403,
                detail=(
                    "Access denied. Your Microsoft account is not assigned to this portal. "
                    "Please ask your administrator to add you to DSS-CP-Admin or DSS-CP-User."
                ),
            )
        resolved_role, role_source = _resolve_role_from_groups(group_identifiers)
        if not resolved_role:
            using_name_based_mapping = any(
                key and not _looks_like_uuid(key)
                for key in settings.azure_group_role_map.keys()
            )
            if using_name_based_mapping:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        "Access denied. Group-name mapping is configured, but Microsoft Graph group-name access "
                        "is not available for this app. Ask your admin to grant GroupMember.Read.All consent "
                        "or switch AZURE_GROUP_ROLE_MAP keys to Entra group object IDs."
                    ),
                )
            raise HTTPException(
                status_code=403,
                detail=(
                    "Access denied. Your Microsoft group is recognized, but no portal role is configured. "
                    "Please ask an administrator to map your Entra group to a portal role."
                ),
            )

        user = crud.upsert_azure_user(
            db=db,
            aad_object_id=aad_id,
            email=email,
            name=name or email,
            resolved_role=resolved_role,
            group_ids=group_ids,
            role_source=role_source,
            fallback_role=settings.azure_fallback_role or "client",
        )

        response = RedirectResponse(url=settings.azure_post_login_redirect_url)
        create_session_cookies(response, db, user)
        response.delete_cookie(OAUTH_STATE_COOKIE, path="/")
        response.delete_cookie(OAUTH_NONCE_COOKIE, path="/")
        response.delete_cookie(OAUTH_VERIFIER_COOKIE, path="/")
        return response
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error during Azure user processing/upsert: {str(e)}")
        raise HTTPException(status_code=400, detail=f"User Processing Error: {str(e)}")
