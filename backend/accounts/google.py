"""Server-side verification of Google Sign-In ID tokens (web and Android use the same endpoint)."""
from django.conf import settings


class GoogleAuthError(Exception):
    pass


class GoogleNotConfigured(GoogleAuthError):
    pass


def verify_id_token(token: str) -> dict:
    """Returns the verified claims. Checks signature, expiry, issuer, audience and email_verified."""
    client_ids = settings.GOOGLE_CLIENT_IDS
    if not client_ids:
        raise GoogleNotConfigured("GOOGLE_CLIENT_IDS is not set.")
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    try:
        claims = id_token.verify_oauth2_token(token, google_requests.Request(), audience=None)
    except ValueError as exc:  # bad signature, expired, malformed
        raise GoogleAuthError(str(exc)) from exc
    if claims.get("aud") not in client_ids:
        raise GoogleAuthError("Token was issued for a different client.")
    if claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise GoogleAuthError("Unexpected issuer.")
    if not claims.get("email") or not claims.get("email_verified"):
        raise GoogleAuthError("Google account email is not verified.")
    return claims
