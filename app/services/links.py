from datetime import datetime, timezone
from typing import Optional, List
import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, get_redis
from app.models import User, Link
from app.security import get_current_user_optional, get_current_user
from app.schemas import LinkCreate, LinkResponse, LinkStats, LinkUpdate, InactiveDaysUpdate
from app.config import settings


router = APIRouter(prefix="/links", tags=["links"])


def generate_short_code(length: int = 6) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


@router.post("/shorten", response_model=LinkResponse, status_code=status.HTTP_201_CREATED)
async def shorten_link(
    payload: LinkCreate,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    # проверяем срок действия ссылки, если он указан
    if payload.expires_at is not None:
        now_utc = datetime.utcnow()
        expires_at = payload.expires_at

        # приводим к UTC
        if expires_at.tzinfo is not None:
            expires_at = expires_at.replace(tzinfo=None)

        if expires_at <= now_utc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="expires_at должно быть в будущем",
            )
    else:
        expires_at = None

    # если пользователь указал свой короткий код, то проверяем уникальность
    if payload.custom_alias:
        short_code = payload.custom_alias

        existing_link = await db.scalar(
            select(Link).where(Link.short_code == short_code)
        )
        if existing_link:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Выбранное короткое имя уже занято",
            )
    else:
        # генерируем случайный короткий код и проверяем совпадение
        short_code = generate_short_code()

        while await db.scalar(select(Link).where(Link.short_code == short_code)):
            short_code = generate_short_code()

    # создаём новую запись ссылки в базе
    new_link = Link(
        short_code=short_code,
        original_url=str(payload.original_url),
        expires_at=expires_at,
        owner_user_id=current_user.id if current_user else None
    )

    db.add(new_link)
    await db.commit()
    await db.refresh(new_link)

    return new_link

# роут со статистикой по ссылке
@router.get('/{short_code}/stats', response_model=LinkStats)
async def get_link_stats(
    short_code: str,
    db: AsyncSession = Depends(get_db)):
    existing_link = await db.scalar(
            select(Link).where(Link.short_code == short_code)
        )
    if not existing_link:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ссылка не найдена",
            )
    return existing_link

# поиск в бд по URL ссылке
@router.get('/search', response_model=LinkResponse)
async def search_url(
    original_url: str = Query(...),
    db: AsyncSession = Depends(get_db)
):
    existing_link = await db.scalar(
            select(Link).where(Link.original_url == original_url)
        )
    if not existing_link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ссылка не найдена")
    
    return existing_link


# изменение количества дней неактивности для автоудаления
@router.put('/inactive-days')
async def update_inactive_days(payload: InactiveDaysUpdate):
    settings.inactive_days = payload.days
    return {"message": f"Срок неактивности установлен: {payload.days} дней"}


# все ссылки текущего пользователя
@router.get('/my', response_model=List[LinkResponse])
async def get_my_links(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(Link).where(Link.owner_user_id == current_user.id))
    
    return result.scalars().all()


# обновление ссылки для авторизованных пользователей
@router.put('/{short_code}', response_model = LinkResponse)
async def put_short_link(
    short_code: str,
    payload: LinkUpdate,
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis), 
    current_user: User = Depends(get_current_user)
):
    existing_link = await db.scalar(
            select(Link).where(Link.short_code == short_code)
        )
    if not existing_link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ссылка не найдена")
    
    if existing_link.owner_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нет прав на изменение ссылки")
    
    existing_link.original_url = str(payload.original_url)

    if payload.expires_at is not None:
        existing_link.expires_at = payload.expires_at
    
    await db.commit()
    await db.refresh(existing_link)
    await redis.delete(short_code)

    return existing_link

# удаление ссылки для авторизованных пользователей
@router.delete("/{short_code}", status_code=204)
async def delete_short_link(
    short_code: str,
    db: AsyncSession = Depends(get_db),
    redis = Depends(get_redis),
    current_user: User = Depends(get_current_user)
):
    existing_link = await db.scalar(
            select(Link).where(Link.short_code == short_code)
        )
    if not existing_link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ссылка не найдена")
    
    if existing_link.owner_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нет прав на удаление ссылки")
    
    await db.delete(existing_link)
    await db.commit()
    await redis.delete(short_code)



@router.get('/{short_code}')
async def get_short_link(
    short_code: str,
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis)
):
    # проверяем кэш в Redis
    cached_url = await redis.get(short_code)
    if cached_url is not None:
        cached_url = cached_url.decode()

    if not cached_url:
        # ищем ссылку в базе данных
        existing_link = await db.scalar(select(Link).where(Link.short_code == short_code))
        if not existing_link:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ссылка не найдена",
            )
        # кладём в кэш для следующих обращений
        await redis.set(short_code, existing_link.original_url)
    else:
        # URL в кэше, но нужен объект из базы для статистики
        existing_link = await db.scalar(select(Link).where(Link.short_code == short_code))

    # проверяем, не истекла ли ссылка
    if existing_link.expires_at is not None:
        expires_at = existing_link.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.utcnow():
            # удаляем просроченную ссылку из кэша
            await redis.delete(short_code)
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="Ссылка истекла",
            )

    # обновляем статистику переходов
    existing_link.clicks += 1
    existing_link.last_accessed_at = datetime.utcnow()
    original_url = existing_link.original_url
    await db.commit()

    # перенаправляем на оригинальный URL
    return RedirectResponse(url=original_url)

