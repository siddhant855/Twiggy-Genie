import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from threading import Lock
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, SecretStr

from app.db import setting, transaction
from app.models import Denied, Profile

router = APIRouter()
bearer = HTTPBearer(auto_error=False)
hasher = PasswordHasher(time_cost=2, memory_cost=32768, parallelism=1)
_buckets = defaultdict(deque)
_lock = Lock()


def throttle(key: str, maximum=60):
    now = time.monotonic()
    with _lock:
        if len(_buckets) > 5000:
            for k in list(_buckets):
                if not _buckets[k] or _buckets[k][-1] < now - 60:
                    del _buckets[k]
        times = _buckets[key]
        while times and times[0] < now - 60:
            times.popleft()
        if len(times) >= maximum:
            raise Denied("RATE_LIMIT", "Please wait a minute before trying again.", 429)
        times.append(now)


def secret():
    key = setting("JWT_SECRET")
    if len(key.encode()) < 32:
        raise RuntimeError("JWT_SECRET needs 32 or more random bytes")
    return key


class Login(BaseModel):
    email: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: SecretStr = Field(min_length=10, max_length=128)


class Signup(Login):
    profile: Profile


class Token(BaseModel):
    token: str


def issue(db, uid, hours):
    sid = uuid4()
    expiry = datetime.now(timezone.utc) + timedelta(hours=hours)
    db.execute("INSERT INTO sessions(id,owner,expires_at) VALUES (%s,%s,%s)", (sid, uid, expiry))
    claims = {"sub": str(uid), "jti": str(sid), "exp": expiry, "iss": "twiggy", "aud": "twiggy-api"}
    return Token(token=jwt.encode(claims, secret(), algorithm="HS256"))


def authenticate(token: str) -> UUID:
    try:
        claims = jwt.decode(token, secret(), algorithms=["HS256"], issuer="twiggy",
                            audience="twiggy-api", options={"require": ["exp", "sub", "jti"]})
        uid, sid = UUID(claims["sub"]), UUID(claims["jti"])
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        raise Denied("AUTH", "Invalid or expired session.", 401) from None
    with transaction() as db:
        session = db.execute("SELECT 1 FROM sessions WHERE id=%s AND owner=%s AND expires_at>now()",
                             (sid, uid)).fetchone()
    if not session:
        raise Denied("AUTH", "Please sign in again.", 401)
    return uid


def credentials(auth: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if not auth:
        raise Denied("AUTH", "Supply a bearer token.", 401)
    return auth.credentials


def current(token: str = Depends(credentials)) -> UUID:
    return authenticate(token)


def create(profile: Profile, account: Signup | None = None):
    uid = uuid4()
    password = hasher.hash(account.password.get_secret_value()) if account else None
    expiry = None if account else datetime.now(timezone.utc) + timedelta(hours=4)
    try:
        with transaction() as db:
            db.execute("INSERT INTO accounts(id,email,password_hash,profile,expires_at) VALUES (%s,%s,%s,%s,%s)",
                       (uid, account.email.lower() if account else None, password, Jsonb(profile.model_dump()), expiry))
            db.execute("INSERT INTO carts(owner) VALUES (%s)", (uid,))
            return issue(db, uid, 24 if account else 4)
    except UniqueViolation:
        raise Denied("EMAIL_TAKEN", "That email is already registered.") from None


@router.post("/api/eval/token")
def eval_token(profile: Profile, request: Request) -> Token:
    throttle("eval:" + request.client.host, 120)
    return create(profile)


@router.post("/api/auth/signup")
def signup(account: Signup, request: Request) -> Token:
    throttle("signup:" + request.client.host, 12)
    return create(account.profile, account)


@router.post("/api/auth/login")
def login(account: Login, request: Request) -> Token:
    throttle("login:" + request.client.host, 25)
    with transaction() as db:
        row = db.execute("SELECT id,password_hash FROM accounts WHERE email=%s",
                         (account.email.lower(),)).fetchone()
    error = Denied("LOGIN", "Email or password is incorrect.", 401)
    if not row:
        raise error
    try:
        hasher.verify(row["password_hash"], account.password.get_secret_value())
    except VerificationError:
        raise error from None
    with transaction() as db:
        return issue(db, row["id"], 24)


@router.post("/api/auth/logout")
def logout(uid: UUID = Depends(current), token: str = Depends(credentials)):
    with transaction() as db:
        sid = jwt.decode(token, secret(), algorithms=["HS256"], audience="twiggy-api",
                         issuer="twiggy")["jti"]
        db.execute("DELETE FROM sessions WHERE owner=%s AND id=%s", (uid, UUID(sid)))
    return {"ok": True}


@router.get("/api/profile")
def get_profile(uid: UUID = Depends(current)) -> Profile:
    with transaction() as db:
        row = db.execute("SELECT profile FROM accounts WHERE id=%s", (uid,)).fetchone()
        return Profile.model_validate(row["profile"])


@router.put("/api/profile")
def replace_profile(profile: Profile, uid: UUID = Depends(current)) -> Profile:
    with transaction() as db:
        db.execute("UPDATE accounts SET profile=%s WHERE id=%s", (Jsonb(profile.model_dump()), uid))
        db.execute("UPDATE carts SET items='{}',limits='{}',version=version+1 WHERE owner=%s", (uid,))
        db.execute("DELETE FROM previews WHERE owner=%s", (uid,))
        db.execute("DELETE FROM invites WHERE owner=%s", (uid,))
    return profile
