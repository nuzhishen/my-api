from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_superuser
from app.crud.role import (
    add_role_to_user,
    create_role,
    get_role,
    get_role_by_name,
    get_roles,
    remove_role_from_user,
)
from app.crud.user import get_user
from app.database import get_db
from app.models.user import User
from app.schemas.user import RoleCreate, RoleRead, UserRead

router = APIRouter()


@router.post("/", response_model=RoleRead, status_code=status.HTTP_201_CREATED)
async def create_role_endpoint(
    role_in: RoleCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_superuser),
):
    if await get_role_by_name(db, role_in.name):
        raise HTTPException(status_code=400, detail="Role already exists")
    return await create_role(db, role_in)


@router.get("/", response_model=list[RoleRead])
async def list_roles(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_superuser),
):
    return await get_roles(db, skip=skip, limit=limit)


@router.post("/users/{user_id}/roles/{role_id}", response_model=UserRead)
async def assign_role(
    user_id: int,
    role_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_superuser),
):
    user = await get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role = await get_role(db, role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    return await add_role_to_user(db, user, role)


@router.delete("/users/{user_id}/roles/{role_id}", response_model=UserRead)
async def remove_role(
    user_id: int,
    role_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_superuser),
):
    user = await get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role = await get_role(db, role_id)
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    return await remove_role_from_user(db, user, role)
