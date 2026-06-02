from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.crud.user import (
    authenticate_user,
    create_refresh_token_record,
    create_user,
    get_refresh_token,
    get_user,
    get_user_by_email,
    get_user_by_username,
    revoke_all_user_tokens,
    revoke_refresh_token,
)
from app.database import get_db
from app.models.user import User
from app.schemas.user import Token, TokenRefresh, UserCreate, UserRead

router = APIRouter()


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(user_in: UserCreate, db: AsyncSession = Depends(get_db)):
    if await get_user_by_email(db, user_in.email):
        raise HTTPException(status_code=400, detail="Email already registered")
    if await get_user_by_username(db, user_in.username):
        raise HTTPException(status_code=400, detail="Username already taken")
    return await create_user(db, user_in)


@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    user = await authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")

    access_token = create_access_token(subject=user.id)
    refresh_token_str, expires_at = create_refresh_token(subject=user.id)
    await create_refresh_token_record(db, refresh_token_str, user.id, expires_at)

    return Token(access_token=access_token, refresh_token=refresh_token_str)


@router.post("/refresh", response_model=Token)
async def refresh_token(token_data: TokenRefresh, db: AsyncSession = Depends(get_db)):
    exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
    )
    try:
        payload = decode_token(token_data.refresh_token)
        if payload.get("type") != "refresh":
            raise exc
        user_id = int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        raise exc

    db_token = await get_refresh_token(db, token_data.refresh_token)
    if not db_token or db_token.revoked:
        raise exc

    user = await get_user(db, user_id)
    if not user or not user.is_active:
        raise exc

    await revoke_refresh_token(db, db_token)

    access_token = create_access_token(subject=user.id)
    refresh_token_str, expires_at = create_refresh_token(subject=user.id)
    await create_refresh_token_record(db, refresh_token_str, user.id, expires_at)

    return Token(access_token=access_token, refresh_token=refresh_token_str)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(token_data: TokenRefresh, db: AsyncSession = Depends(get_db)):
    db_token = await get_refresh_token(db, token_data.refresh_token)
    if db_token and not db_token.revoked:
        await revoke_refresh_token(db, db_token)


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    await revoke_all_user_tokens(db, current_user.id)
