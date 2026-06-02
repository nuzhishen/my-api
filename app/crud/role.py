from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.user import Role, User
from app.schemas.user import RoleCreate


async def get_role(db: AsyncSession, role_id: int) -> Role | None:
    result = await db.execute(select(Role).where(Role.id == role_id))
    return result.scalar_one_or_none()


async def get_role_by_name(db: AsyncSession, name: str) -> Role | None:
    result = await db.execute(select(Role).where(Role.name == name))
    return result.scalar_one_or_none()


async def get_roles(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[Role]:
    result = await db.execute(select(Role).offset(skip).limit(limit))
    return list(result.scalars().all())


async def create_role(db: AsyncSession, role_in: RoleCreate) -> Role:
    role = Role(**role_in.model_dump())
    db.add(role)
    await db.flush()
    return role


async def add_role_to_user(db: AsyncSession, user: User, role: Role) -> User:
    await db.refresh(user, ["roles"])
    if role not in user.roles:
        user.roles.append(role)
        await db.flush()
    await db.refresh(user, ["roles"])
    return user


async def remove_role_from_user(db: AsyncSession, user: User, role: Role) -> User:
    await db.refresh(user, ["roles"])
    if role in user.roles:
        user.roles.remove(role)
        await db.flush()
    await db.refresh(user, ["roles"])
    return user
