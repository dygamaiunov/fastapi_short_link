import jwt
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.deps import get_db
from app.models import User

password_hash = PasswordHash.recommended()

# строгая схема для авторизации
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# мягкая схема для коротких ссылок
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="/auth/login",auto_error=False)

# хэшируем пароль
def hash_password(password: str):
    return password_hash.hash(password)

# верифицируем его
def verify_password(plain_password: str, hashed_password: str):
    return password_hash.verify(plain_password, hashed_password)

# получаем из бд юзера
async def get_user(db: AsyncSession, username: str):
    result = await db.execute(select(User).where(User.username == username))
    return result.scalar_one_or_none()

# собираем вышеперечисленные функции для аутентификации
async def authenticate_user(db: AsyncSession, username: str, password: str):
    user = await get_user(db, username)
    if not user:
        return False
    if not verify_password(password, user.password_hash):
        return False
    return user

# создаем jwt токен
def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.access_token_expires))
    to_encode.update({"exp": expire})
    return jwt.encode(
        to_encode,
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm)

# декодируем jwt токен
def decode_access_token(token: str):
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm])

# по токену получаем текущего юзера
async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)]):

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"})

    try:
        payload = decode_access_token(token)
        username = payload.get("sub")
        if username is None:
            raise credentials_exception
    except InvalidTokenError:
        raise credentials_exception

    user = await get_user(db, username)
    if user is None:
        raise credentials_exception

    return user

# опциональное получение текущего пользователя (необходимо для функционала укорачивания ссылок)
async def get_current_user_optional(token: Annotated[str | None, Depends(oauth2_scheme_optional)],
    db: Annotated[AsyncSession, Depends(get_db)]):
    if not token:
        return None

    try:
        payload = decode_access_token(token)
        username = payload.get("sub")
        if username is None:
            return None
    except InvalidTokenError:
        return None

    user = await get_user(db, username)
    if user is None:
        return None

    return user