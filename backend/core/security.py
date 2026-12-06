import base64
import hashlib
import hmac
import json
import secrets
import time

from backend.core.config import loadSettings
from backend.core.errors import ServiceUnavailable

PASSWORD_ITERATIONS = 600000
PASSWORD_SALT_BYTES = 16
DUMMY_PASSWORD_HASH = "pbkdf2_sha256$600000$AAAAAAAAAAAAAAAAAAAAAA$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
TOKEN_ISSUER = "distributed-data-center"


class InvalidToken(ValueError):
    pass


def hashPassword(password: str) -> str:
    salt = secrets.token_bytes(PASSWORD_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${encodePart(salt)}${encodePart(digest)}"


def verifyPassword(password: str, encoded: str) -> bool:
    try:
        algorithm, raw_iterations, raw_salt, raw_digest = encoded.split("$")
        iterations = int(raw_iterations)
        salt, expected = decodePart(raw_salt), decodePart(raw_digest)
        if algorithm != "pbkdf2_sha256" or not 100000 <= iterations <= 1000000 or len(salt) != PASSWORD_SALT_BYTES:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual, expected)
    except (AttributeError, ValueError, TypeError):
        return False


def createAccessToken(user_id: int) -> tuple[str, int]:
    settings = loadSettings()
    secret = requireTokenSecret(settings.auth_jwt_secret)
    if settings.auth_token_expire_minutes < 1:
        raise ServiceUnavailable("AUTH_TOKEN_EXPIRE_MINUTES must be positive")
    issued_at = int(time.time())
    expires_in = settings.auth_token_expire_minutes * 60
    header = encodeJson({"alg": "HS256", "typ": "JWT"})
    claims = encodeJson({"iss": TOKEN_ISSUER, "sub": str(user_id), "iat": issued_at, "exp": issued_at + expires_in})
    signing_input = f"{header}.{claims}"
    signature = hmac.new(secret, signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{encodePart(signature)}", expires_in


def readAccessToken(token: str, now: int | None = None) -> int:
    try:
        header_part, claims_part, signature_part = token.split(".")
        secret = requireTokenSecret(loadSettings().auth_jwt_secret)
        signing_input = f"{header_part}.{claims_part}"
        expected = hmac.new(secret, signing_input.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, decodePart(signature_part)):
            raise InvalidToken("Invalid token signature")
        header = json.loads(decodePart(header_part))
        claims = json.loads(decodePart(claims_part))
        timestamp = int(time.time()) if now is None else now
        if header != {"alg": "HS256", "typ": "JWT"} or claims.get("iss") != TOKEN_ISSUER:
            raise InvalidToken("Invalid token claims")
        if not isinstance(claims.get("exp"), int) or claims["exp"] <= timestamp:
            raise InvalidToken("Token has expired")
        user_id = int(claims["sub"])
        if user_id < 1:
            raise InvalidToken("Invalid token subject")
        return user_id
    except InvalidToken:
        raise
    except (ValueError, TypeError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise InvalidToken("Invalid access token") from error


def requireTokenSecret(value: str) -> bytes:
    if len(value) < 32:
        raise ServiceUnavailable("Configure AUTH_JWT_SECRET with at least 32 characters")
    return value.encode("utf-8")


def encodeJson(value: dict[str, object]) -> str:
    raw = json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return encodePart(raw)


def encodePart(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def decodePart(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
