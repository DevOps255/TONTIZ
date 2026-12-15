import hashlib
import hmac
import os
import secrets

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from tontine.db import connect
from tontine.metrics import LOGIN_FAILURES

router = APIRouter(prefix="/api/auth")

class Credentials(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+$")
    password: str = Field(min_length=10, max_length=128)

def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)

def _digest(token: str) -> str:
    # Only the digest is stored, so a database leak exposes no usable session
    return hashlib.sha256(token.encode()).hexdigest()

def _open_session(conn, response: Response, user_id: int) -> None:
    token = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO sessions VALUES (%s, %s, now() + interval '7 days')",
        (_digest(token), user_id),
    )
    secure = os.getenv("COOKIE_SECURE", "1") == "1"
    response.set_cookie("session", token, httponly=True, samesite="strict",
                        secure=secure, max_age=604800)

@router.post("/register", status_code=201)
def register(body: Credentials, response: Response, conn=Depends(connect)):
    salt = os.urandom(16)
    row = conn.execute(
        "INSERT INTO users (email, password, salt) VALUES (%s, %s, %s) "
        "ON CONFLICT DO NOTHING RETURNING id",
        (body.email.lower(), _hash(body.password, salt), salt),
    ).fetchone()
    if not row:
        raise HTTPException(409, "Compte déjà existant")
    _open_session(conn, response, row["id"])

@router.post("/login")
def login(body: Credentials, response: Response, conn=Depends(connect)):
    email = body.email.lower()
    conn.execute("INSERT INTO login_attempts (email) VALUES (%s)", (email,))
    # Commit now: the error raised below would otherwise roll the attempt back
    conn.commit()
    tries = conn.execute(
        "SELECT count(*) AS n FROM login_attempts "
        "WHERE email = %s AND at > now() - interval '15 minutes'", (email,)
    ).fetchone()["n"]
    if tries > 5:
        raise HTTPException(429, "Trop d'essais, réessayez dans 15 minutes")
    user = conn.execute(
        "SELECT * FROM users WHERE email = %s", (body.email.lower(),)
    ).fetchone()
    # Hash even for unknown emails so timing does not reveal which accounts exist
    attempt = _hash(body.password, user["salt"] if user else bytes(16))
    if not user or not hmac.compare_digest(attempt, user["password"]):
        LOGIN_FAILURES.inc()
        raise HTTPException(401, "Identifiants incorrects")
    conn.execute("DELETE FROM login_attempts WHERE email = %s", (email,))
    _open_session(conn, response, user["id"])

@router.post("/logout")
def logout(response: Response, session: str = Cookie(""), conn=Depends(connect)):
    conn.execute("DELETE FROM sessions WHERE token_hash = %s", (_digest(session),))
    response.delete_cookie("session")

def current_user(session: str = Cookie(""), conn=Depends(connect)) -> int:
    row = conn.execute(
        "SELECT user_id FROM sessions WHERE token_hash = %s AND expires_at > now()",
        (_digest(session),),
    ).fetchone()
    if not row:
        raise HTTPException(401, "Connexion requise")
    return row["user_id"]
