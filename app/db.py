from app.config import settings
from sqlalchemy.orm import declarative_base
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.ext.asyncio import async_sessionmaker

Base = declarative_base()

engine = create_async_engine(settings.db_url)

async_session_maker = async_sessionmaker(bind=engine)
