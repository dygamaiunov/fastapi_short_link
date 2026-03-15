from app.db import async_session_maker
from app.cache import client

async def get_db():
    async with async_session_maker() as session:
        yield session

async def get_redis():
    yield client



