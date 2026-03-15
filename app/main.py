import asyncio
from fastapi import FastAPI, Depends
from app.deps import get_db, get_redis
from app.routers.auth import router as auth_router
from app.services.links import router as links_router
from sqlalchemy import text
from app.tasks import run_cleanup_loop

app = FastAPI(title="Short Link Service")
app.include_router(auth_router)
app.include_router(links_router)

@app.on_event("startup")
async def startup():
    asyncio.create_task(run_cleanup_loop())


@app.get("/ping")
def ping():
    return {"ok": True}

@app.get("/health/db")
async def db_health_check(db_dep = Depends(get_db)):
    await db_dep.execute(text('SELECT 1;'))
    return {"db": "ok"}

@app.get("/health/redis")
async def redis_health_check(redis_dep = Depends(get_redis)):
    await redis_dep.ping()
    return {"redis": "PONG"}

