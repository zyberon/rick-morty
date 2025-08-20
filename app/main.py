from fastapi import FastAPI, HTTPException, Depends, Query
from rick_client import RickClient
from tasks import upsert_characters
from cache import get_cached
from db import init_db
from models import Character
from config import settings
import json
from typing import Literal, List
import redis.asyncio as aioredis
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
from aiolimiter import AsyncLimiter
from cache import get_redis


app = FastAPI(title="Rick Filter Service")

engine = create_async_engine(settings.DATABASE_URL, future=True, echo=False)
async_session = sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)
redis = None
limiter = AsyncLimiter(settings.RATE_LIMIT, settings.RATE_LIMIT_WINDOW_SECONDS)

rick = RickClient()

@app.on_event("startup")
async def startup():
    await init_db()
    
    await get_redis()

@app.on_event("shutdown")
async def shutdown():
    await rick.close()

async def get_characters_from_cache_or_db():
    cached = await get_cached("human_alive_earth_chars")
    if cached:
        print("Using cache")
        return json.loads(cached)
    else:
        print("Reading from DB")
        async with async_session() as session:
            result = await session.execute(select(Character))
            chars = [dict(
                id=c.rm_id,
                name=c.name,
                status=c.status,
                species=c.species,
                origin=c.origin,
                location=c.location,
                image=c.image,
                url=c.url
            ) for c in result.scalars()]
            return chars


def paginate_and_sort(characters, page: int, limit: int, sort_by: str, order: str):
    start = (page - 1) * limit
    end = start + limit
    page_items = characters[start:end]

    reverse = order == "desc"
    try:
        page_items.sort(key=lambda x: x.get(sort_by), reverse=reverse)
    except KeyError:
        raise HTTPException(status_code=400, detail=f"Invalid sort field: {sort_by}")

    return {
        "page": page,
        "limit": limit,
        "total": len(characters),
        "results": page_items
    }


@app.post("/fetch-and-store", summary="Fetch from RM API, store in Postgres and cache")
async def fetch_and_store(force: bool = False):
    async with limiter:
      cached = await get_cached("human_alive_earth_chars")
      if cached and not force:
          return {"from_cache": True, "count": len(json.loads(cached))}
      try:
        async with limiter:
          results = await rick.fetch_human_alive_earth()
      except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
      await upsert_characters(results)
      return {"from_cache": False, "count": len(results)}


@app.get("/characters", summary="List characters cached or db")
async def list_characters(
    page: int = Query(1, ge=1),
    limit: int = Query(1000, ge=1, le=1000),
    sort_by: Literal["id", "name"] = Query("id"),
    order: Literal["asc", "desc"] = Query("asc"),
):
    async with limiter:
        characters = await get_characters_from_cache_or_db()
        return paginate_and_sort(characters, page, limit, sort_by, order)
    
async def get_redis():
    global redis
    if redis is None:
        redis = aioredis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
    return redis

@app.get("/healthcheck")
async def healthcheck():
    async with limiter:
        results = {"database": False, "redis": False}

        try:
            async with async_session() as session:
                await session.execute(select(1))
            results["database"] = True
        except SQLAlchemyError as e:
            print("Database error:", e)
            results["database"] = False

        try:
            r = await get_redis()
            await r.ping()
            results["redis"] = True
        except Exception as e:
            print("Redis error:", e)
            results["redis"] = False

        if all(results.values()):
            return {"status": "ok", "details": results}
        else:
            raise HTTPException(status_code=503, detail={"status": "error", "details": results})
