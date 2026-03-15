import asyncio
from datetime import datetime, timedelta

from sqlalchemy import select, or_, and_

from app.db import async_session_maker
from app.models import Link
from app.cache import client
from app.config import settings


# удаление всех истёкших ссылок из базы и кэша
async def cleanup_expired_links():
    async with async_session_maker() as db:
        result = await db.execute(
            select(Link).where(
                Link.expires_at != None,
                Link.expires_at < datetime.utcnow()
            )
        )
        expired_links = result.scalars().all()

        for link in expired_links:
            await client.delete(link.short_code)
            await db.delete(link)

        await db.commit()


# удаление ссылок, по которым не переходили n дней
async def cleanup_inactive_links():
    threshold = datetime.utcnow() - timedelta(days=settings.inactive_days)

    async with async_session_maker() as db:
        result = await db.execute(
            select(Link).where(
                or_(
                    # ссылки, по которым переходили, но давно
                    and_(
                        Link.last_accessed_at != None,
                        Link.last_accessed_at < threshold
                    ),
                    # ссылки, по которым ни разу не переходили и созданы давно
                    and_(
                        Link.last_accessed_at == None,
                        Link.created_at < threshold
                    )))
        )
        inactive_links = result.scalars().all()

        for link in inactive_links:
            await client.delete(link.short_code)
            await db.delete(link)

        await db.commit()


# фоновый цикл очистки - запускается раз в 10 минут
async def run_cleanup_loop():
    while True:
        try:
            await cleanup_expired_links()
            await cleanup_inactive_links()
        except Exception:
            pass
        await asyncio.sleep(600)