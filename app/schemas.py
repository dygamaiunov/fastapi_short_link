from datetime import datetime
from typing import Optional

from pydantic import BaseModel, HttpUrl, ConfigDict


class UserRegister(BaseModel):
    username: str  # логин
    password: str  # пароль в открытом виде, потом будет захэширован


class UserLogin(BaseModel):
    username: str  # логин для входа в систему
    password: str  # пароль 


class Token(BaseModel):
    access_token: str  # JWT-токен
    token_type: str  # тип токена


class LinkCreate(BaseModel):
    original_url: HttpUrl  # исходная длинная ссылка, которую нужно сократить
    custom_alias: Optional[str] = None  # пользовательский короткий alias, если пользователь хочет задать его сам
    expires_at: Optional[datetime] = None  # дата и время истечения срока годности ссылки


class LinkUpdate(BaseModel):
    original_url: Optional[HttpUrl] = None  # новый original_url, если пользователь хочет изменить исходную ссылку
    expires_at: Optional[datetime] = None  # новый срок жизни ссылки, если пользователь хочет изменить время истечения срока годности


class LinkResponse(BaseModel):
    id: int  # внутренний id ссылки в бд
    short_code: str  # короткий код, по которому будет работать редирект
    original_url: HttpUrl  # исходная длинная ссылка
    expires_at: Optional[datetime] = None  # дата и время истечения ссылки, если срок годности был задан
    created_at: datetime  # дата и время создания короткой ссылки
    clicks: int  # количество переходов по короткой ссылке
    last_accessed_at: Optional[datetime] = None  # дата и время последнего перехода по ссылке
    owner_user_id: Optional[int] = None  # id владельца ссылки, если ссылка создана авторизованным пользователем

    model_config = ConfigDict(from_attributes=True)  # позволит создавать response схему из ORM объекта SQLAlchemy


class LinkStats(BaseModel):
    short_code: str  # короткий код ссылки, по которой запрашивается статистика
    original_url: HttpUrl  # исходная длинная ссылка
    created_at: datetime  # дата и время создания ссылки
    expires_at: Optional[datetime] = None  # срок годности ссылки, если он установлен
    clicks: int  # общее количество переходов по ссылке
    last_accessed_at: Optional[datetime] = None  # время последнего перехода по ссылке

    model_config = ConfigDict(from_attributes=True)  # позволяет собирать ответ напрямую из ORM-модели


class LinkSearchItem(BaseModel):
    id: int  # id найденной ссылки в базе
    short_code: str  # короткий код найденной ссылки
    original_url: HttpUrl  # исходная длинная ссылка, по которой выполнялся поиск
    created_at: datetime  # дата и время создания найденной ссылки
    expires_at: Optional[datetime] = None  # дата истечения найденной ссылки, если задана

    model_config = ConfigDict(from_attributes=True)  # позволяет вернуть список ORM объектов как список Pydantic схем


class InactiveDaysUpdate(BaseModel):
    days: int