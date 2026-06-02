import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.pool import StaticPool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.main import app

# In-memory SQLite: StaticPool shares one connection so all sessions see the same data.
test_engine = create_async_engine(
    "sqlite+aiosqlite:///:memory:",
    echo=False,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSessionLocal = async_sessionmaker(test_engine, expire_on_commit=False)


async def override_get_db():
    async with TestSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    async with TestSessionLocal() as session:
        yield session
        await session.commit()


@pytest_asyncio.fixture
async def test_user(client: AsyncClient) -> dict:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "user@example.com", "username": "testuser", "password": "password123"},
    )
    assert resp.status_code == 201
    return resp.json()


@pytest_asyncio.fixture
async def test_superuser(db_session: AsyncSession):
    from app.crud.user import create_user
    from app.schemas.user import UserCreate

    user = await create_user(
        db_session,
        UserCreate(email="admin@example.com", username="admin", password="adminpass123"),
    )
    user.is_superuser = True
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def user_tokens(client: AsyncClient, test_user: dict) -> dict:
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "user@example.com", "password": "password123"},
    )
    assert resp.status_code == 200
    return resp.json()


@pytest_asyncio.fixture
async def admin_tokens(client: AsyncClient, test_superuser) -> dict:
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "admin@example.com", "password": "adminpass123"},
    )
    assert resp.status_code == 200
    return resp.json()


@pytest_asyncio.fixture
async def user_headers(user_tokens: dict) -> dict:
    return {"Authorization": f"Bearer {user_tokens['access_token']}"}


@pytest_asyncio.fixture
async def admin_headers(admin_tokens: dict) -> dict:
    return {"Authorization": f"Bearer {admin_tokens['access_token']}"}
