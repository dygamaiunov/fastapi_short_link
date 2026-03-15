# Short Link Service

API-сервис сокращения ссылок на FastAPI с поддержкой кэширования (Redis), авторизации (JWT) и автоматической очистки истёкших/неиспользуемых ссылок

## Технологии

- **FastAPI** - веб-фреймворк
- **PostgreSQL** - основная база данных
- **Redis** - кэширование ссылок
- **SQLAlchemy** (async) - ORM
- **Alembic** - миграции БД
- **Docker / Docker Compose** - контейнеризация

## Запуск

### Docker Compose (рекомендуется)

```bash
docker-compose up --build
```

Сервис будет доступен по адресу `https://fastapi-short-link-app.onrender.com`

### Локально

1. Установите зависимости:

```bash
pip install -r requirements.txt
```

2. Запустите PostgreSQL и Redis (например, через Docker):

```bash
docker-compose up postgres redis
```

3. Создайте файл `.env` в корне проекта:

```
DB_URL=postgresql+asyncpg://short_user:short_pass@localhost:5432/shortener
REDIS_URL=redis://localhost:6379/0
JWT_SECRET=your_secret_key
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRES=60
INACTIVE_DAYS=30
```

4. Примените миграции:

```bash
alembic upgrade head
```

5. Запустите сервер:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Описание API

Интерактивная документация доступна по адресу `http://localhost:8000/docs`.

### Авторизация

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/auth/register` | Регистрация пользователя |
| POST | `/auth/login` | Авторизация, получение JWT-токена |

### Ссылки

| Метод | Путь | Авторизация | Описание |
|-------|------|-------------|----------|
| POST | `/links/shorten` | Опционально | Создание короткой ссылки |
| GET | `/links/{short_code}` | Нет | Редирект на оригинальный URL |
| GET | `/links/{short_code}/stats` | Нет | Статистика по ссылке |
| GET | `/links/search?original_url={url}` | Нет | Поиск ссылки по оригинальному URL |
| GET | `/links/my` | Да | Все ссылки текущего пользователя |
| PUT | `/links/{short_code}` | Да (владелец) | Обновление ссылки |
| DELETE | `/links/{short_code}` | Да (владелец) | Удаление ссылки |
| PUT | `/links/inactive-days` | Нет | Установка срока неактивности (дни) |

## Примеры запросов

### Регистрация

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "testuser", "password": "testpass"}'
```

### Логин

```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "testuser", "password": "testpass"}'
```

Ответ:
```json
{"access_token": "eyJ...", "token_type": "bearer"}
```

### Создание короткой ссылки

Без авторизации:
```bash
curl -X POST http://localhost:8000/links/shorten \
  -H "Content-Type: application/json" \
  -d '{"original_url": "https://google.com"}'
```

С кастомным алиасом и сроком действия:
```bash
curl -X POST http://localhost:8000/links/shorten \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <TOKEN>" \
  -d '{"original_url": "https://google.com", "custom_alias": "my-google", "expires_at": "2026-12-31T23:59:00"}'
```

### Редирект

```bash
curl -v http://localhost:8000/links/my-google
```

### Статистика

```bash
curl http://localhost:8000/links/my-google/stats
```

Ответ:
```json
{
  "short_code": "my-google",
  "original_url": "https://google.com/",
  "created_at": "2026-03-15T12:00:00",
  "expires_at": "2026-12-31T23:59:00",
  "clicks": 5,
  "last_accessed_at": "2026-03-15T14:30:00"
}
```

### Поиск по оригинальному URL

```bash
curl "http://localhost:8000/links/search?original_url=https://google.com/"
```

### Мои ссылки

```bash
curl http://localhost:8000/links/my \
  -H "Authorization: Bearer <TOKEN>"
```

### Обновление ссылки

```bash
curl -X PUT http://localhost:8000/links/my-google \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <TOKEN>" \
  -d '{"original_url": "https://github.com"}'
```

### Удаление ссылки

```bash
curl -X DELETE http://localhost:8000/links/my-google \
  -H "Authorization: Bearer <TOKEN>"
```

### Установка срока неактивности

```bash
curl -X PUT http://localhost:8000/links/inactive-days \
  -H "Content-Type: application/json" \
  -d '{"days": 7}'
```

## Описание БД

### Таблица `users`

| Поле | Тип | Описание |
|------|-----|----------|
| id | Integer, PK | Уникальный идентификатор |
| username | String, unique | Имя пользователя |
| password_hash | String | Хэш пароля |
| created_at | Timestamp | Дата регистрации |

### Таблица `links`

| Поле | Тип | Описание |
|------|-----|----------|
| id | Integer, PK | Уникальный идентификатор |
| short_code | String, unique | Короткий код ссылки |
| original_url | String | Оригинальный URL |
| created_at | Timestamp | Дата создания |
| expires_at | Timestamp, nullable | Срок действия ссылки |
| clicks | Integer | Количество переходов |
| last_accessed_at | Timestamp, nullable | Дата последнего перехода |
| owner_user_id | Integer, FK -> users.id, nullable | Владелец ссылки |

## Кэширование

- При первом переходе по короткой ссылке оригинальный URL кэшируется в Redis.
- Последующие переходы берут URL из кэша, минуя запрос к БД.
- При обновлении или удалении ссылки кэш инвалидируется.
- При истечении срока ссылки кэш очищается.

## Фоновые задачи

- Каждые 10 минут запускается очистка истёкших ссылок (с `expires_at` в прошлом).
- Каждые 10 минут запускается очистка неиспользуемых ссылок (без переходов дольше N дней, настраивается через `PUT /links/inactive-days`).
